variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "project_name" {
  type    = string
  default = "rag-document-intelligence"
}

variable "db_username" {
  type    = string
  default = "raguser"
}

variable "db_password" {
  type      = string
  sensitive = true
}
