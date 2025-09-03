# pulumi-aws-infra-blueprint
⚡ Infrastructure as Code with Pulumi on AWS — deploy a secure VPC 🌐 with public/private subnets, Internet/NAT gateways, a hardened bastion host 🛡️, and a private EC2 instance running MySQL 🗄️. Includes automated SSH key setup, security groups, and random DB password generation 🔑.
1. **Create a Secure VPC [we use pulumi]**
   <img width="3564" height="1443" alt="1 pulumi-up" src="https://github.com/user-attachments/assets/0309a806-aa58-42a6-ba35-fbe13b0a448f" />
   **1.1.  Pulumi Stack Output**
    <img width="1749" height="648" alt="2 pulumi-stack-output" src="https://github.com/user-attachments/assets/5fadd548-5a32-4d51-841e-73df144880a8" />
2. **Bastion Host in Public Subnet**
   <img width="2634" height="1242" alt="3 SSH session screenshot to the bastion as ops " src="https://github.com/user-attachments/assets/e32e9d0b-982b-4a44-bd2e-a165264167e4" />
3. **Private EC2 Instance**
   <img width="1551" height="144" alt="4 SSH session screenshot to the private instance via the bastion " src="https://github.com/user-attachments/assets/99ed133e-487f-4c84-8d31-c370103a8055" />
  *Here we see that the private EC2 can't be publicly accessible, so no jump allowed from local machine.*
4. **Install & Manage MySQL with systemd**
   <img width="3459" height="1383" alt="5  systemctl status mysqld " src="https://github.com/user-attachments/assets/51557dcb-b697-43f1-b730-0b20a2c34bf3" />
   
   *in our script we already installed properly now we check whether it is running or not*
   
   **4.1 appuser access the only db he got permission**
   <img width="2145" height="336" alt="6  database appuser access db" src="https://github.com/user-attachments/assets/df4c06f8-d794-469a-a693-0459fd75fb8e" />
5. **End‑to‑End Connectivity Validation**
   <img width="2835" height="414" alt="7  curl or ping amazon aws" src="https://github.com/user-attachments/assets/a90eebeb-1aac-4bf3-af27-d0e76ab49389" />

    *We check ping from private ec2 to aws amazon for ensuring NAT working properly*
   
   **5.1 Verifying MySQL connectivity with `appuser` (`SELECT 1;`)**
   <img width="1875" height="792" alt="8  working 1-1 mysql" src="https://github.com/user-attachments/assets/bf6b4af2-9577-4615-a532-ac39da890ea5" />

   *appuser can log in and successfully run queries against the database.*

6. **Clean Infrastructure Teardown**
   <img width="2814" height="1359" alt="9  pulumi destroy" src="https://github.com/user-attachments/assets/b852a9cf-21d4-4945-91d5-810936c8460c" />

   *destroy the resources using pulumi*


   
