# Documentation

Project documentation is grouped by concern so both developers can find and update the same design decisions while working across the stack.

- `roadmap.md`: staged path from the current prototype to a release-ready product
- `architecture/`: system boundaries and design decisions
- `api/`: API contracts and endpoint conventions
- `database/`: schema and data ownership notes
- `security/`: security, privacy, and audit requirements; see
  [audit logging](security/audit-logging.md) and
  [user data request intake](security/privacy-requests.md)
- `operations/`: environment templates, pilot hosting review, release gates, and recovery runbooks;
  see [staging and production configuration](operations/environment-configuration.md);
  see the [production security review](operations/production-security-review.md),
  [connected Supabase project review](operations/supabase-project-review.md),
  and [incident response](operations/incident-response.md)
- `ai-ml/`: ML assumptions, datasets, and inference contracts; begin with
  [model governance](ai-ml/model-governance.md)
- `development/`: local workflows, testing, and contribution practices
  including [accessibility and locale support](development/accessibility-localization.md)
