# Publishing releases

Python and the extension have independent semantic versions. Review tests and
merge the release changes to `main`. Create and push an annotated tag matching
the Python version, for example `v0.2.0`. The release workflow validates the
tag, builds the sdist, wheel and universal VSIX, and prepares a draft GitHub release with
SHA-256 checksums and generated notes. Review and publish the draft on GitHub.

For PyPI, a project owner configures a Trusted Publisher with GitHub owner
`YESSS-STAR`, repository `beutilogs`, workflow `pypi.yml`, and environment
`pypi`. Configure approvals on the GitHub environment as appropriate. Run **Publish to PyPI** from `main` with the reviewed
GitHub release tag. The workflow verifies the published artifacts against
the release checksums before uploading. Check `python -m pip install beutilogs==0.2.0` from a
fresh environment after publication.

For Visual Studio Marketplace, verify ownership of the `yesss-star` publisher
and create a PAT with Marketplace (Manage) scope. Log in with
`npx vsce login yesss-star`, then publish the reviewed artifact using
`npx vsce publish --packagePath ../dist/beutilogs-0.1.0.vsix` from the extension directory.

For Open VSX, create or obtain access to namespace `yesss-star`, create an
Open VSX access token, and run
`npx ovsx publish ../dist/beutilogs-0.1.0.vsix --pat "$OVSX_PAT"`.
Keep credentials in the shell, credential store or deployment secrets.
Verify both registry listings and keep the VSIX on GitHub Releases.
