"""Writes scripts/logos.json: brand logos (one 24x24 path + brand color) for the tools in the stack workflow.

Source: Simple Icons (https://simpleicons.org, CC0 1.0; a few icons carry their own license, kept in the json),
pinned version below. Run it again (network needed)
when a tool is added to PIPELINE in build.py; tools missing from Simple Icons get a monogram badge instead.
"""
import base64
import json
import re
import urllib.request
from pathlib import Path

VERSION = "16.38.0"
CDN = f"https://cdn.jsdelivr.net/npm/simple-icons@{VERSION}"
# tool name in build.py -> Simple Icons slug
SLUGS = {"Go": "go", "Python": "python", "TypeScript": "typescript", "JavaScript": "javascript", "Shell": "gnubash",
         "FastAPI": "fastapi", "Gin": "gin", "React": "react", "NestJS": "nestjs", "Tailwind CSS": "tailwindcss",
         "PostgreSQL": "postgresql", "MySQL": "mysql", "SQLite": "sqlite", "PyTorch": "pytorch",
         "scikit-learn": "scikitlearn", "pandas": "pandas", "Jupyter": "jupyter", "Git": "git", "GitHub": "github",
         "GitLab": "gitlab", "GitHub Actions": "githubactions", "GitLab CI": "gitlab", "Docker": "docker",
         "Docker Compose": "docker", "Dev Containers": "developmentcontainers", "Kubernetes": "kubernetes",
         "Terraform": "terraform", "Linux": "linux", "Alpine Linux": "alpinelinux"}


# tools Simple Icons does not have: the project's own artwork, embedded as an isolated svg image (it has its own
# styles and gradients). (light url, dark url or None, viewBox crop or None, license / terms, source page)
ART = {
    "gRPC": ("https://raw.githubusercontent.com/cncf/artwork/main/projects/grpc/icon/color/grpc-icon-color.svg",
             "https://raw.githubusercontent.com/cncf/artwork/main/projects/grpc/icon/white/grpc-icon-white.svg",
             "-3.78 101.47 114 156.81", "Linux Foundation trademark guidelines", "https://github.com/cncf/artwork"),
    "k0s": ("https://raw.githubusercontent.com/k0sproject/k0s/main/docs/img/k0s-logo-2025-horizontal.svg",
            "https://raw.githubusercontent.com/k0sproject/k0s/main/docs/img/k0s-logo-2025-horizontal-inverted.svg",
            "0 0 122 123", "k0s project artwork", "https://github.com/k0sproject/k0s/tree/main/docs/img"),
    "SeaweedFS": ("https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/note/icon.svg", None, None,
                  "Apache-2.0", "https://github.com/seaweedfs/seaweedfs/tree/master/note"),
}
# extra clip (in the artwork's units) for a crop that would still show part of the next letter: gRPC keeps its
# arrows over the full width but only the "g" below them
CLIP = {"gRPC": "M-10 95H120V166H86V270H-10Z"}
# PXE is a protocol with no logo: a screen booting from the network, drawn here (24x24, even-odd), text color
DRAWN = {"PXE boot": "M2 3h20v13H2zM4 5v9h16V5zM9 18h6v3H9zM11 6.5h2v3.5h2.5L12 13.5 8.5 10H11z"}


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()


def main() -> None:
    data = {i["slug"]: i for i in json.loads(get(f"{CDN}/data/simple-icons.json")) if "slug" in i}
    out = {"source": f"Simple Icons {VERSION} (CC0 1.0), https://simpleicons.org", "logos": {}}
    for tool, slug in SLUGS.items():
        svg = get(f"{CDN}/icons/{slug}.svg").decode()
        logo = {"path": re.search(r' d="([^"]+)"', svg).group(1), "hex": "#" + data[slug]["hex"].lower()}
        if "license" in data[slug]:   # a few icons are not CC0: keep their license and source for attribution
            logo["license"] = data[slug]["license"].get("type", "")
            logo["from"] = data[slug].get("source", "")
        out["logos"][tool] = logo
    for tool, (light, dark, crop, terms, page) in ART.items():
        logo = {"license": terms, "from": page}
        for mode, url in (("light", light), ("dark", dark or light)):
            svg = get(url).decode()
            svg = re.sub(r"<\?xml[^>]*>\s*", "", svg)
            if crop:   # keep only the icon part of a horizontal logo
                svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{crop}"', svg, count=1)
            if tool in CLIP:
                head = svg.index(">", svg.index("<svg")) + 1
                svg = (svg[:head] + f'<clipPath id="mkclip"><path d="{CLIP[tool]}"/></clipPath><g clip-path="url(#mkclip)">'
                       + svg[head:svg.rindex("</svg>")] + "</g></svg>")
            for _ in range(2):   # drop the root's width and height: the viewBox alone sets the aspect ratio
                svg = re.sub(r'(<svg[^>]*?)\s(?:width|height)="[^"]*"', r"\1", svg, count=1)
            logo[mode] = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
        out["logos"][tool] = logo
    for tool, path in DRAWN.items():
        out["logos"][tool] = {"path": path, "hex": None, "evenodd": True}
    dst = Path(__file__).with_name("logos.json")
    dst.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {len(out['logos'])} logos to {dst}")


if __name__ == "__main__":
    main()
