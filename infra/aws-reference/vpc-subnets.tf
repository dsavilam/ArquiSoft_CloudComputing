# ==============================================================================
# Referencia IaC (Terraform): Arquitectura VPC Multi-AZ en AWS
# Ilustra los conceptos de clase: Región, 2 AZs, Subnets Públicas (IGW) y
# Subnets Privadas (NAT Gateway) para desplegar CloudDeploy Hub en AWS Fargate.
# ==============================================================================

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

resource "aws_vpc" "clouddeploy_vpc" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "clouddeploy-vpc" }
}

# Internet Gateway para acceso desde Internet a Subnets Públicas
resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.clouddeploy_vpc.id
  tags   = { Name = "clouddeploy-igw" }
}

# Subnets Públicas en 2 Zonas de Disponibilidad (ALB + NAT Gateway)
resource "aws_subnet" "public_az1" {
  vpc_id                  = aws_vpc.clouddeploy_vpc.id
  cidr_block              = "10.0.1.0/24"
  availability_zone       = "us-east-1a"
  map_public_ip_on_launch = true
  tags                    = { Name = "public-subnet-az1", Tier = "Public" }
}

resource "aws_subnet" "public_az2" {
  vpc_id                  = aws_vpc.clouddeploy_vpc.id
  cidr_block              = "10.0.2.0/24"
  availability_zone       = "us-east-1b"
  map_public_ip_on_launch = true
  tags                    = { Name = "public-subnet-az2", Tier = "Public" }
}

# Subnets Privadas en 2 AZs (AWS Fargate Tasks + Worker + Endpoints DynamoDB/S3/SQS)
resource "aws_subnet" "private_az1" {
  vpc_id            = aws_vpc.clouddeploy_vpc.id
  cidr_block        = "10.0.11.0/24"
  availability_zone = "us-east-1a"
  tags              = { Name = "private-subnet-az1", Tier = "Private" }
}

resource "aws_subnet" "private_az2" {
  vpc_id            = aws_vpc.clouddeploy_vpc.id
  cidr_block        = "10.0.12.0/24"
  availability_zone = "us-east-1b"
  tags              = { Name = "private-subnet-az2", Tier = "Private" }
}

# NAT Gateway en Subnet Pública para salida controlada a Internet desde Subnets Privadas
resource "aws_eip" "nat_eip" {
  domain = "vpc"
}

resource "aws_nat_gateway" "nat_gw" {
  allocation_id = aws_eip.nat_eip.id
  subnet_id     = aws_subnet.public_az1.id
  depends_on    = [aws_internet_gateway.igw]
  tags          = { Name = "clouddeploy-nat-gw" }
}

# Route Table Pública -> 0.0.0.0/0 hacia Internet Gateway
resource "aws_route_table" "public_rt" {
  vpc_id = aws_vpc.clouddeploy_vpc.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.igw.id
  }
}

resource "aws_route_table_association" "pub_az1" {
  subnet_id      = aws_subnet.public_az1.id
  route_table_id = aws_route_table.public_rt.id
}

resource "aws_route_table_association" "pub_az2" {
  subnet_id      = aws_subnet.public_az2.id
  route_table_id = aws_route_table.public_rt.id
}

# Route Table Privada -> 0.0.0.0/0 hacia NAT Gateway (sin tráfico entrante desde Internet)
resource "aws_route_table" "private_rt" {
  vpc_id = aws_vpc.clouddeploy_vpc.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.nat_gw.id
  }
}

resource "aws_route_table_association" "priv_az1" {
  subnet_id      = aws_subnet.private_az1.id
  route_table_id = aws_route_table.private_rt.id
}

resource "aws_route_table_association" "priv_az2" {
  subnet_id      = aws_subnet.private_az2.id
  route_table_id = aws_route_table.private_rt.id
}
