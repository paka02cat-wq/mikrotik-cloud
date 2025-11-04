variable "name_prefix" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "source_sg_id" { type = string }
variable "db_name" { type = string, default = "app" }
variable "username" { type = string, default = "app" }
variable "password" { type = string }
variable "instance_class" { type = string, default = "db.t4g.micro" }
variable "allocated_storage" { type = number, default = 20 }
variable "engine_version" { type = string, default = "16.3" }
