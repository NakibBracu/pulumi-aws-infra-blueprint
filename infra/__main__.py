import pulumi
import pulumi_aws as aws
import subprocess
import secrets
import string

# ----------------------------
# Config
# ----------------------------
config = pulumi.Config("pulumi-aws-infra-blueprint-dev") # we need to change it for every pulumi project name according to
my_public_ip = config.require("myPublicIp")          # e.g. "103.191.50.64"
private_key_path = config.require("privateKeyPath")  # e.g. "./MyNewKeyPair.pem"
ssh_key_name = config.require("sshKeyName")          # e.g. "MyNewKeyPair"

# Extract public key from PEM using ssh-keygen
ssh_pub_key = subprocess.check_output(
    ["ssh-keygen", "-y", "-f", private_key_path],
    text=True
).strip()

# Generate a secure random DB password
alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
db_password = pulumi.Output.secret(
    ''.join(secrets.choice(alphabet) for i in range(16))
)
pulumi.export("db_password", pulumi.Output.secret(db_password))

# ----------------------------
# VPC and Subnets
# ----------------------------
vpc = aws.ec2.Vpc("my-vpc",
    cidr_block="10.0.0.0/16",
    tags={"Name": "my-vpc"}
)
pulumi.export("vpc_id", vpc.id)

public_subnet = aws.ec2.Subnet("public-subnet",
    vpc_id=vpc.id,
    cidr_block="10.0.1.0/24",
    availability_zone="ap-southeast-1a",
    map_public_ip_on_launch=True,
    tags={"Name": "public-subnet"}
)
pulumi.export("public_subnet_id", public_subnet.id)

private_subnet = aws.ec2.Subnet("private-subnet",
    vpc_id=vpc.id,
    cidr_block="10.0.2.0/24",
    availability_zone="ap-southeast-1a",
    tags={"Name": "private-subnet"}
)
pulumi.export("private_subnet_id", private_subnet.id)

# ----------------------------
# Internet Gateway and NAT
# ----------------------------
igw = aws.ec2.InternetGateway("internet-gateway",
    vpc_id=vpc.id,
    tags={"Name": "igw"}
)
pulumi.export("igw_id", igw.id)

public_route_table = aws.ec2.RouteTable("public-route-table",
    vpc_id=vpc.id,
    tags={"Name": "rt-public"}
)

aws.ec2.Route("igw-route",
    route_table_id=public_route_table.id,
    destination_cidr_block="0.0.0.0/0",
    gateway_id=igw.id
)

aws.ec2.RouteTableAssociation("public-route-table-association",
    subnet_id=public_subnet.id,
    route_table_id=public_route_table.id
)
pulumi.export("public_route_table_id", public_route_table.id)

eip = aws.ec2.Eip("nat-eip")

nat_gateway = aws.ec2.NatGateway("nat-gateway",
    subnet_id=public_subnet.id,
    allocation_id=eip.id,
    tags={"Name": "nat"}
)
pulumi.export("nat_gateway_id", nat_gateway.id)

private_route_table = aws.ec2.RouteTable("private-route-table",
    vpc_id=vpc.id,
    tags={"Name": "rt-private"}
)

aws.ec2.Route("nat-route",
    route_table_id=private_route_table.id,
    destination_cidr_block="0.0.0.0/0",
    nat_gateway_id=nat_gateway.id
)

aws.ec2.RouteTableAssociation("private-route-table-association",
    subnet_id=private_subnet.id,
    route_table_id=private_route_table.id
)
pulumi.export("private_route_table_id", private_route_table.id)

# ----------------------------
# Security Groups
# ----------------------------
# Bastion SG - SSH only from your IP
bastion_sg = aws.ec2.SecurityGroup("bastion-sg",
    vpc_id=vpc.id,
    description="Allow SSH only from my IP",
    ingress=[{
        "protocol": "tcp",
        "from_port": 22,
        "to_port": 22,
        "cidr_blocks": [f"{my_public_ip}/32"]
    }],
    egress=[{
        "protocol": "-1",
        "from_port": 0,
        "to_port": 0,
        "cidr_blocks": ["0.0.0.0/0"]
    }]
)

# Private SG - SSH only from Bastion SG, MySQL only from Bastion SG
private_sg = aws.ec2.SecurityGroup("app-sg",
    vpc_id=vpc.id,
    description="Allow SSH/MySQL from bastion only",
    ingress=[
        {
            "protocol": "tcp",
            "from_port": 22,
            "to_port": 22,
            "security_groups": [bastion_sg.id]
        },
        {
            "protocol": "tcp",
            "from_port": 3306,
            "to_port": 3306,
            "security_groups": [bastion_sg.id]
        }
    ],
    egress=[{
        "protocol": "-1",
        "from_port": 0,
        "to_port": 0,
        "cidr_blocks": ["0.0.0.0/0"]
    }]
)

# ----------------------------
# Bastion Instance
# ----------------------------
ami_id = "ami-060e277c0d4cce553"  # Ubuntu 24.04 LTS in ap-southeast-1

bastion_userdata = f"""#!/bin/bash
useradd -m -s /bin/bash ops
mkdir -p /home/ops/.ssh
echo "{ssh_pub_key}" > /home/ops/.ssh/authorized_keys
chown -R ops:ops /home/ops/.ssh
chmod 600 /home/ops/.ssh/authorized_keys
echo "ops ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers.d/ops
sed -i 's/^PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
sed -i 's/^PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart sshd
"""

bastion_instance = aws.ec2.Instance("bastion",
    instance_type="t2.micro",
    ami=ami_id,
    subnet_id=public_subnet.id,
    vpc_security_group_ids=[bastion_sg.id],
    associate_public_ip_address=True,
    user_data=bastion_userdata,
    key_name=ssh_key_name,   # config-driven
    tags={"Name": "bastion-ec2"}
)
pulumi.export("bastion_instance_id", bastion_instance.id)
pulumi.export("bastion_public_ip", bastion_instance.public_ip)

# ----------------------------
# Private Instance with MySQL
# ----------------------------
def build_private_userdata(password):
    return f"""#!/bin/bash
# Update system and install MariaDB 10.5
yum update -y
amazon-linux-extras enable mariadb10.5 -y
yum install -y mariadb-server

# Configure MariaDB to listen on all interfaces
cat <<EOF > /etc/my.cnf.d/bind.cnf
[mysqld]
bind-address=0.0.0.0
EOF

# Enable and start MariaDB service
systemctl enable mariadb
systemctl start mariadb

# Wait until MariaDB is ready
until mysqladmin ping >/dev/null 2>&1; do
  echo "Waiting for MariaDB to start..."
  sleep 5
done

# Secure setup: create database and user
mysql -e "CREATE DATABASE IF NOT EXISTS appdb;"
mysql -e "CREATE USER IF NOT EXISTS 'appuser'@'%' IDENTIFIED BY '{password}';"
mysql -e "GRANT ALL PRIVILEGES ON appdb.* TO 'appuser'@'%';"
mysql -e "FLUSH PRIVILEGES;"
"""


amazon_linux_2 = aws.ec2.get_ami(
    most_recent=True,
    owners=["amazon"],
    filters=[
        {"name": "name", "values": ["amzn2-ami-hvm-*-x86_64-gp2"]},
    ],
)

private_instance = aws.ec2.Instance("private-instance",
    instance_type="t2.micro",
    ami=amazon_linux_2.id,
    subnet_id=private_subnet.id,
    vpc_security_group_ids=[private_sg.id],
    key_name=ssh_key_name,   # config-driven
    user_data=db_password.apply(build_private_userdata),
    tags={"Name": "private-ec2"}
)

pulumi.export("private_instance_id", private_instance.id)
pulumi.export("private_instance_private_ip", private_instance.private_ip)
