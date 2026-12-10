# The root domain points to GitHub Pages (four IPv4 and four IPv6 addresses), and www to the
# repository's address. TTL 1 is Cloudflare's "automatic".

resource "cloudflare_dns_record" "apex_a" {
  for_each = toset(local.github_pages_ipv4)

  zone_id = local.zone_id
  name    = local.domain
  type    = "A"
  content = each.value
  ttl     = 1
  proxied = local.proxied
  comment = "GitHub Pages (Terraform)"
}

resource "cloudflare_dns_record" "apex_aaaa" {
  for_each = toset(local.github_pages_ipv6)

  zone_id = local.zone_id
  name    = local.domain
  type    = "AAAA"
  content = each.value
  ttl     = 1
  proxied = local.proxied
  comment = "GitHub Pages (Terraform)"
}

resource "cloudflare_dns_record" "www" {
  zone_id = local.zone_id
  name    = "www.${local.domain}"
  type    = "CNAME"
  content = "arthurceicorrea.github.io"
  ttl     = 1
  proxied = local.proxied
  comment = "Redirects to the root domain (Terraform)"
}

# Proves to GitHub that the domain belongs to this account: only it can publish a GitHub Pages site on it.
# The value is public by nature (anyone can read the DNS); it is not a secret.
resource "cloudflare_dns_record" "github_pages_challenge" {
  zone_id = local.zone_id
  name    = "_github-pages-challenge-arthurceicorrea.${local.domain}"
  type    = "TXT"
  content = "\"e16d1f7bd81d0221019e1ed80ea7fb\""
  ttl     = 1
  comment = "GitHub Pages domain verification (Terraform)"
}
