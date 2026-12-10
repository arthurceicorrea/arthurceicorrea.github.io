# Zone settings. Those that concern traffic only act with the proxy on.
locals {
  zone_settings = {
    # Cloudflare → GitHub Pages over HTTPS too, checking GitHub's certificate ("Full (strict)").
    ssl = "strict"
    # http:// becomes https:// already at Cloudflare.
    always_use_https = "on"
    min_tls_version  = "1.2"
    # Off because they rewrite the HTML: Email Obfuscation and Rocket Loader inject third-party
    # scripts, which the security policy would block and ADR 4 forbids; Automatic HTTPS Rewrites
    # changes the links, which are all https already.
    email_obfuscation        = "off"
    rocket_loader            = "off"
    automatic_https_rewrites = "off"
  }
}

resource "cloudflare_zone_setting" "this" {
  for_each = local.zone_settings

  zone_id    = local.zone_id
  setting_id = each.key
  value      = each.value
}

# Bot protection features that change the pages or can block legitimate visits:
# - enable_js: injects a detection script into every page (third-party, blocked by the CSP);
# - fight_mode: challenges automated traffic, including the pipeline's check of the live site;
# - crawler_protection: the "labyrinth" that inserts hidden links into the pages;
# - is_robots_txt_managed: would put Cloudflare's rules ahead of the site's robots.txt;
# - ai_bots_protection: would block AI bots, which contradicts the site's robots.txt "Allow: /".
# Privacy: turning on any of these features makes Cloudflare set cookies in the visitor's browser
# (for example, __cf_bm), and the site would no longer be "no cookies". That requires changing the
# privacy page (src/privacy.html and the [privacy] table in src/content/) and the footer's sentence.
# The live check (ci/monitor.py) fails if any response from the site carries Set-Cookie.
resource "cloudflare_bot_management" "this" {
  zone_id               = local.zone_id
  enable_js             = false
  fight_mode            = false
  crawler_protection    = "disabled"
  is_robots_txt_managed = false
  ai_bots_protection    = "disabled"
}
