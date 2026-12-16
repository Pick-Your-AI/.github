# Organization vocabulary roadmap

Draft, as of 2026-12-12. This roadmap records local documentation work and open decisions; it does not activate policy, permissions, ownership, automation or publication.

| Milestone | Status | Remaining evidence |
| --- | --- | --- |
| Publish local vocabulary index, glossary and roadmap | in_progress | Independent review and merge; receiving Knowledge-Base review. |
| Confirm term meanings and upper-class mappings | planned | Repository/organization maintainers review these drafts against the governing source files and Knowledge-Base dictionary. |
| Confirm CODEOWNERS for this repository and KB hand-back | blocked | Owner confirmation of the proposed lead and eligible reviewers. The Knowledge Base file names Organization Maintainers and Review Leads. Verify team write access and required code-owner review on its default branch. Existing `.github/CODEOWNERS` only names the brand-check exception. |
| Decide whether any terms are eligible to freeze | planned | Explicit owner and receiving dictionary approval; no freeze requested here. |
| Assess agent-readable surfaces and inoculation adoption | planned | Review a proposed root `llms.txt` for agents reading public repository docs. Point it at the [versioned dictionary](https://github.com/Pick-Your-AI/Knowledge-Base/tree/de48464bda7d75b4bb7936aa80469dc228ecf4cf/dictionary) and [research contract v1](https://github.com/Pick-Your-AI/pick-your-ai-research/tree/d4bdca479f78439b3b98e7418b37acbaccbaa63c/contracts/v1). The [Pullfrog workflow](.github/workflows/pullfrog.yml) accepts a dispatch prompt. Its use of the local guidance needs verification. |
| Consolidate and propagate org guidance | planned | Knowledge-Base #10/#11 and separate owner acceptance; no org-wide rollout is claimed. |
