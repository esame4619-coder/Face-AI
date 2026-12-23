variable "tenancy_ocid" {
  type = string
}
variable "user_ocid" {
  type = string
}
variable "fingerprint" {
  type = string
}
variable "private_key_path" {
  type = string
}
variable "region" {
  type = string
}
variable "compartment_ocid" {
  type = string
}
variable "image_ocid" {
  type = string
}
variable "ssh_public_key" {
  type = string
}
variable "ssh_ingress_cidr" {
  type        = string
  description = "Your trusted public IP in CIDR notation, for example 203.0.113.10/32."
  validation {
    condition     = can(cidrnetmask(var.ssh_ingress_cidr))
    error_message = "ssh_ingress_cidr must be a valid CIDR range. Avoid 0.0.0.0/0 for SSH."
  }
}
variable "ocpus" {
  type    = number
  default = 2
  validation {
    condition     = var.ocpus > 0 && var.ocpus <= 4
    error_message = "A1 Always Free candidate allocation is limited to at most 4 OCPUs per tenancy."
  }
}
variable "memory_gbs" {
  type    = number
  default = 12
  validation {
    condition     = var.memory_gbs >= 1 && var.memory_gbs <= 24
    error_message = "A1 Always Free candidate allocation is limited to at most 24 GB RAM per tenancy."
  }
}
