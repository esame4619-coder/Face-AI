variable "tenancy_ocid" { type = string }
variable "user_ocid" { type = string }
variable "fingerprint" { type = string }
variable "private_key_path" { type = string }
variable "region" { type = string }
variable "compartment_ocid" { type = string }
variable "image_ocid" { type = string }
variable "ssh_public_key" { type = string }
variable "ocpus" {
  type = number
  default = 2
  validation {
    condition = var.ocpus > 0 && var.ocpus <= 4
    error_message = "A1 Always Free candidate allocation is limited to at most 4 OCPUs."
  }
}
variable "memory_gbs" {
  type = number
  default = 12
  validation {
    condition = var.memory_gbs >= 1 && var.memory_gbs <= 24
    error_message = "A1 Always Free candidate allocation is limited to at most 24 GB RAM."
  }
}
