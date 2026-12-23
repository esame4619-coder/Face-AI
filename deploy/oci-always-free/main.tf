terraform {
  required_version = ">= 1.6.0"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = "~> 6.0"
    }
  }
}

provider "oci" {
  tenancy_ocid     = var.tenancy_ocid
  user_ocid        = var.user_ocid
  fingerprint      = var.fingerprint
  private_key_path = var.private_key_path
  region           = var.region
}

data "oci_identity_availability_domains" "ads" {
  compartment_id = var.tenancy_ocid
}

data "oci_core_images" "oracle_linux_aarch64" {
  compartment_id           = var.compartment_ocid
  operating_system         = "Oracle Linux"
  operating_system_version = "9"
  shape                    = "VM.Standard.A1.Flex"
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
}

resource "oci_core_virtual_network" "general_ai" {
  lifecycle {
    prevent_destroy = true
  }
  compartment_id = var.compartment_ocid
  display_name   = "general-ai-free-vcn"
  cidr_block     = "10.42.0.0/16"
  dns_label      = "generalai"
}

resource "oci_core_internet_gateway" "general_ai" {
  lifecycle {
    prevent_destroy = true
  }
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_virtual_network.general_ai.id
  display_name   = "general-ai-free-igw"
  enabled        = true
}

resource "oci_core_route_table" "general_ai" {
  lifecycle {
    prevent_destroy = true
  }
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_virtual_network.general_ai.id
  display_name   = "general-ai-free-routes"
  route_rules {
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    network_entity_id = oci_core_internet_gateway.general_ai.id
  }
}

resource "oci_core_security_list" "general_ai" {
  lifecycle {
    prevent_destroy = true
  }
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_virtual_network.general_ai.id
  display_name   = "general-ai-worker-security"
  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }
  ingress_security_rules {
    protocol = "6"
    source   = var.ssh_ingress_cidr
    tcp_options {
      min = 22
      max = 22
    }
  }
  ingress_security_rules {
    protocol = "6"
    source   = "0.0.0.0/0"
    tcp_options {
      min = 80
      max = 80
    }
  }
  ingress_security_rules {
    protocol = "6"
    source   = "0.0.0.0/0"
    tcp_options {
      min = 443
      max = 443
    }
  }
}

resource "oci_core_subnet" "general_ai" {
  lifecycle {
    prevent_destroy = true
  }
  compartment_id             = var.compartment_ocid
  vcn_id                     = oci_core_virtual_network.general_ai.id
  display_name               = "general-ai-public-subnet"
  cidr_block                 = "10.42.1.0/24"
  route_table_id             = oci_core_route_table.general_ai.id
  security_list_ids          = [oci_core_security_list.general_ai.id]
  prohibit_public_ip_on_vnic = false
  dns_label                  = "worker"
}

resource "oci_core_instance" "media_worker" {
  lifecycle {
    prevent_destroy = true
  }
  compartment_id      = var.compartment_ocid
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[0].name
  display_name        = "general-ai-media-worker"
  shape               = "VM.Standard.A1.Flex"
  shape_config {
    ocpus         = var.ocpus
    memory_in_gbs = var.memory_gbs
  }
  source_details {
    source_type             = "image"
    source_id               = data.oci_core_images.oracle_linux_aarch64.images[0].id
    boot_volume_size_in_gbs = 50
  }
  create_vnic_details {
    subnet_id        = oci_core_subnet.general_ai.id
    assign_public_ip = true
    hostname_label   = "gaimedia"
  }
  metadata = {
    ssh_authorized_keys = var.ssh_public_key
    user_data           = base64encode(file("${path.module}/cloud-init.yaml"))
  }
  freeform_tags = {
    Project    = "GeneralAI"
    CostPolicy = "AlwaysFreeCandidate"
  }
}
