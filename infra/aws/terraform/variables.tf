variable "project_name" { type = string }
variable "environment"  { type = string }
variable "region"       { type = string }

variable "vpc_cidr" { type = string, default = "10.0.0.0/16" }
variable "azs" { type = list(string), default = [] }
variable "public_subnet_cidrs" { type = list(string), default = ["10.0.1.0/24", "10.0.2.0/24"] }
variable "private_subnet_cidrs" { type = list(string), default = ["10.0.11.0/24", "10.0.12.0/24"] }

variable "domain_name" { type = string, default = "" }
variable "hosted_zone_id" { type = string, default = "" }

variable "db_password" {
  type      = string
  sensitive = true
  default   = "change-me"
}

variable "daraja_consumer_key" { type = string, default = "" }
variable "daraja_consumer_secret" { type = string, default = "" }
variable "daraja_passkey" { type = string, default = "" }

locals {
  name_prefix = "${var.project_name}-${var.environment}"
}
