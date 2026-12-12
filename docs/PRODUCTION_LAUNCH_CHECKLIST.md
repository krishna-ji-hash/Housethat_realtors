# Production Launch Checklist

## A. Infrastructure (Phase 5B+)

- [ ] VPS provisioned; SSH keys; firewall
- [ ] Staging host confirmed (`staging.housethat.co.in` or alternate)
- [ ] Production host confirmed (`housethat.co.in` or alternate)
- [ ] DNS pointed only when cutover approved
- [ ] TLS certificates issued and verified
- [ ] PostgreSQL created (separate staging/prod)
- [ ] `.env` secrets stored outside Git
- [ ] Gunicorn + Nginx running
- [ ] `manage.py check --deploy` clean on host (HSTS planned)
- [ ] Backups scheduled + restore drill
- [ ] `crm_run_automation` timer approved and installed
- [ ] SMTP decision documented (password reset)

## B. Security

- [ ] `DEBUG=0`, strong `SECRET_KEY`, MFA required for privileged roles
- [ ] Admin/CRM not exposed unnecessarily
- [ ] Media does not serve `/backups/` or `.env`
- [ ] Staging basic auth + `X-Robots-Tag: noindex`

## C. Content / compliance gate (from Phase 3)

- [ ] Dummy/test projects unpublished or archived
- [ ] Real inventory uploaded and verified
- [ ] Pricing / specs verified
- [ ] RERA numbers verified where claimed
- [ ] Homepage placements approved
- [ ] Builder + sector CMS copy verified
- [ ] Privacy Policy approved and published
- [ ] Terms approved and published
- [ ] Disclaimer approved
- [ ] Company phone/email/address correct
- [ ] Testimonials only if genuine/approved (empty is OK)

## D. Functional acceptance

- [ ] Phase 4 CRM workflows re-checked on staging
- [ ] Canonical `/properties/` + showcase `/project/` policy intact
- [ ] Compare remains RERA-only
- [ ] Public enquiry → CRM lead works without external APIs

## E. Go / No-go

**Staging** may open privately before section C is complete.  
**Public production launch** remains **blocked** until sections A–D are signed off.
