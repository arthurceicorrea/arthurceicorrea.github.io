# The domain neither sends nor receives e-mail. These three records tell the world so, so that no one
# can send forged messages in the name of @arthurceicorrea.dev: Gmail, Outlook and the others refuse them.

# Null MX (RFC 7505): the domain receives no e-mail.
resource "cloudflare_dns_record" "null_mx" {
  zone_id  = local.zone_id
  name     = local.domain
  type     = "MX"
  content  = "."
  priority = 0
  ttl      = 1
  comment  = "Domain without e-mail (Terraform)"
}

# SPF: no server is authorized to send e-mail for the domain.
resource "cloudflare_dns_record" "spf" {
  zone_id = local.zone_id
  name    = local.domain
  type    = "TXT"
  content = "\"v=spf1 -all\""
  ttl     = 1
  comment = "Domain without e-mail (Terraform)"
}

# DMARC: reject every message that claims to come from the domain, and from its subdomains too. No
# address for reports (rua), so no data is sent to anyone.
resource "cloudflare_dns_record" "dmarc" {
  zone_id = local.zone_id
  name    = "_dmarc.${local.domain}"
  type    = "TXT"
  content = "\"v=DMARC1; p=reject; sp=reject; adkim=s; aspf=s\""
  ttl     = 1
  comment = "Domain without e-mail (Terraform)"
}
