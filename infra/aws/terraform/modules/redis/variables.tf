variable "name_prefix" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "source_sg_id" { type = string }
variable "node_type" { type = string, default = "cache.t4g.micro" }
variable "engine_version" { type = string, default = "7.0" }
variable "port" { type = number, default = 6379 }
