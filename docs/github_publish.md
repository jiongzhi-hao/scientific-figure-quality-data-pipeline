# Publishing To Public GitHub

Create an empty public repository on GitHub, for example:

```text
scientific-figure-quality-data-pipeline
```

Then run these commands from this folder:

```bash
git init
git add .
git commit -m "Initial public portfolio version"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/scientific-figure-quality-data-pipeline.git
git push -u origin main
```

Recommended GitHub repository description:

```text
Public portfolio version of my capstone data pipeline for multimodal scientific figure quality assessment.
```

Recommended README note:

```text
The original team repository is hosted on University of Sydney GitHub Enterprise and is not publicly accessible. This repository is a cleaned personal showcase version of my data-team contribution.
```

