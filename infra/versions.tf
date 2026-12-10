# Exact versions of Terraform and of the Cloudflare provider, like the repository's other tools.
# The .terraform.lock.hcl, versioned beside it, also pins the hashes of the downloaded provider.
terraform {
  required_version = "= 1.17.2"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "= 5.29.0"
    }
  }

  # The state (the record of what already exists at Cloudflare) is kept in an R2 bucket of the account
  # itself, through the S3-compatible API. The checks below are AWS's own and do not apply to R2.
  # The credentials come from AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY: in the pipeline, the read-only
  # key; on Arthur's machine, the write key. Never in a file.
  backend "s3" {
    bucket = "arthurceicorrea-tfstate"
    key    = "site/terraform.tfstate"
    region = "auto"
    endpoints = {
      s3 = "https://3cf0e51a420453b823441b187b412db5.r2.cloudflarestorage.com"
    }
    use_path_style              = true
    skip_credentials_validation = true
    skip_metadata_api_check     = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_s3_checksum            = true
    # locks the state during apply, so two runs do not write it at the same time
    use_lockfile = true
  }
}

# The token comes from CLOUDFLARE_API_TOKEN: in the pipeline, the read-only token; on Arthur's machine, the edit token.
provider "cloudflare" {}
