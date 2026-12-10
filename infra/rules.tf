# Rules that only act with Cloudflare's proxy on (local.proxied). They are ready from now on,
# so that turning the proxy on is the only change in that pull request.

# www.arthurceicorrea.dev/any/path?x=1 → https://arthurceicorrea.dev/any/path?x=1
resource "cloudflare_ruleset" "redirect_www" {
  zone_id = local.zone_id
  name    = "Redirects"
  kind    = "zone"
  phase   = "http_request_dynamic_redirect"

  rules = [{
    ref         = "www_to_apex"
    description = "www to the root domain, keeping path and parameters"
    expression  = "(http.host eq \"www.${local.domain}\")"
    action      = "redirect"
    action_parameters = {
      from_value = {
        status_code           = 301
        preserve_query_string = true
        target_url = {
          expression = "concat(\"https://${local.domain}\", http.request.uri.path)"
        }
      }
    }
  }]
}

# Security headers GitHub Pages does not let a site set.
# - Content-Security-Policy: only frame-ancestors, which does not work in a meta tag (ADR 2). The rest of
#   the policy stays in the pages' meta tag; the browser applies both, and neither loosens the other.
# - Strict-Transport-Security: the browser uses only HTTPS on the domain for a year. .dev already requires
#   HTTPS for the whole top-level domain; the header repeats the rule for this domain and its subdomains.
# - X-Content-Type-Options: the browser does not try to guess a file's type.
# - Referrer-Policy: the same as the pages' meta tag; no origin address is sent to other sites.
# - Permissions-Policy: denies features the site does not use. The clipboard is not on the list,
#   because the copy e-mail button needs it.
resource "cloudflare_ruleset" "security_headers" {
  zone_id = local.zone_id
  name    = "Security headers"
  kind    = "zone"
  phase   = "http_response_headers_transform"

  rules = [{
    ref         = "security_headers"
    description = "Security headers on every response from the site"
    expression  = "(http.host eq \"${local.domain}\")"
    action      = "rewrite"
    action_parameters = {
      headers = {
        "Content-Security-Policy" = {
          operation = "set"
          value     = "frame-ancestors 'none'"
        }
        "Strict-Transport-Security" = {
          operation = "set"
          value     = "max-age=31536000; includeSubDomains"
        }
        "X-Content-Type-Options" = {
          operation = "set"
          value     = "nosniff"
        }
        "Referrer-Policy" = {
          operation = "set"
          value     = "no-referrer"
        }
        "Permissions-Policy" = {
          operation = "set"
          value     = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), hid=(), midi=(), bluetooth=(), browsing-topics=()"
        }
      }
    }
  }]
}
