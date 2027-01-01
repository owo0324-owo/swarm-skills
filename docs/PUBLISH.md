# Publication checklist (pre-release, not yet published)

Suggested repository: swarm-skills
Suggested tag: v0.1.0-experimental
Suggested visibility: Public only after the owner approves release and contents.

1. MIT license selected by the owner; the repository LICENSE carries Copyright (c) 2027 owo0324-owo. Verify licensing applies only to material the owner has the right to license; do not include third-party copyrighted materials without authorization.
2. Review all files before public upload. Run tools/privacy_check.py and review its limitations, SAFETY.md, SECURITY.md, PRIVACY_REVIEW.md, and the actual staged files. The candidate includes only the provided synthetic benchmark, reviewed public evidence summaries and skills/docs; no native transcripts. Follow .gitignore but do not treat it as a security boundary. Review staged files, including hidden files.
3. In a new GitHub repository, upload the contents of this root (not the enclosing folder or a random Downloads tree). Keep repo settings, remote setup and identity under the owner's control. Do not upload private histories or machine paths.
4. Run the local checks and GitHub Actions once enabled. CI runs only offline package/integrity and evaluator self-tests, no model requests.
5. Create a GitHub pre-release with tag v0.1.0-experimental and release notes from CHANGELOG.md. Clearly state V2.2 instruction identity and historical 12-run evidence (E01/S02 only).
6. If desired, attach ZIPs generated from the approved repository after licensing. No automatic publication or remote push is included.

## Suggested release summary

Bionic-native two-Skill experimental distribution. This is a packaging-only V0.1 release: unchanged V2.2 instructions, unchanged V1.2 benchmark, and 12 historical native benchmark runs (public narrative privacy-reviewed; scores unchanged). The study does not demonstrate speedups, security certification or accuracy improvements across tasks. Other agent frameworks are planned for a future release, independently, without cross-framework communication.
