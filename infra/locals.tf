locals {
  domain  = "arthurceicorrea.dev"
  zone_id = "238d98d094ce6bb5abd277b62568055d"

  # Cloudflare's proxy. It started off, because GitHub only issues the domain's certificate when the DNS
  # points straight to its IPs. With the certificate issued and "Enforce HTTPS" checked (2026-11-25),
  # the proxy was turned on: visitors talk to Cloudflare, which adds the security headers, redirects
  # www and fetches the pages from GitHub Pages over HTTPS, checking its certificate.
  proxied = true

  # GitHub Pages' addresses for a root domain, according to GitHub's documentation.
  github_pages_ipv4 = ["185.199.108.153", "185.199.109.153", "185.199.110.153", "185.199.111.153"]
  github_pages_ipv6 = ["2606:50c0:8000::153", "2606:50c0:8001::153", "2606:50c0:8002::153", "2606:50c0:8003::153"]
}
