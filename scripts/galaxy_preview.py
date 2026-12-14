"""Build the isolated comparison page. Nothing is written to the README."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
from shutil import copyfile

from preview import SHELL
from snapshot import SERVICE
from svg import ROOT

STYLE = """
main{overflow:visible}
header{position:sticky;top:0;z-index:2;border-radius:8px 8px 0 0;height:52px;gap:6px;padding:0 14px}
header label{display:flex;align-items:center;gap:8px}
nav{display:flex;gap:1px;padding:2px;border:1px solid var(--line);border-radius:8px;background:var(--bg)}
button{font:inherit;color:var(--dim);background:transparent;padding:5px 12px;cursor:pointer;border:0;border-radius:5px}
button[aria-pressed=true]{background:light-dark(#dcf0ff,#163456);color:light-dark(#0756a2,#a7d6ff)}
#scene{scroll-margin-top:69px}
@media(max-width:600px){header>span{display:none}header{padding:0 12px;border-radius:0}header label{gap:4px}}
@media(max-width:340px){header label span{display:none}}
"""
CONTROLS = """
<nav aria-label="Compare contribution graphics">
<button type="button" data-mode="galaxy" aria-pressed="true">Galaxy</button>
<button type="button" data-mode="pacman" aria-pressed="false">Pac-Man</button></nav>
"""
SWITCH = r"""
const scene = document.querySelector('#scene');
const art = scene.nextElementSibling;
const modes = Array.from(document.querySelectorAll('button[data-mode]'));
const variants = {galaxy: art.innerHTML, pacman: document.querySelector('#arcade').innerHTML};
function show(mode, focus) {
  scene.textContent = mode === 'galaxy' ? '03 / Contribution galaxy' : '03 / Contribution arcade';
  art.innerHTML = variants[mode];
  for (const button of modes) button.setAttribute('aria-pressed', String(mode === button.dataset.mode));
  applyTheme();
  if (focus) scene.scrollIntoView({block:'start'});
}
for (const button of modes) button.addEventListener('click', () => {
  const mode = button.dataset.mode;
  history.replaceState(null, '', location.pathname + location.search + '#' + mode);
  show(mode, true);
});
function applyTheme() {
  const theme = picker.value;
  document.documentElement.style.colorScheme = theme === 'auto' ? 'light dark' : theme;
  for (const source of document.querySelectorAll('source')) {
    if (source.media.includes('prefers-color-scheme')) source.dataset.themeMedia = source.media;
    const media = source.dataset.themeMedia;
    if (media) source.media = theme === 'auto' ? media : media.replace(/\(prefers-color-scheme: dark\)/g,theme === 'dark' ? '(min-width: 0px)' : '(max-width: 0px)');
  }
}
picker.addEventListener('change', applyTheme);
const preset = new URLSearchParams(location.search).get('theme');
if (preset === 'light' || preset === 'dark') picker.value = preset;
show(location.hash === '#pacman' ? 'pacman' : 'galaxy', false);
if (location.hash === '#galaxy' || location.hash === '#pacman') {
  window.addEventListener('load', () => scene.scrollIntoView({block: 'start'}), {once:true});
}
"""


class StaticImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = set()

    def handle_starttag(self, tag, attrs):
        if tag in ("source", "img"):
            path = dict(attrs)["srcset" if tag == "source" else "src"]
            if path.startswith("assets/"):
                self.files.add(path)


def build(destination):
    readme = (ROOT / "README.md").read_text(encoding="utf8")
    start = readme.index("<h3>03 / Contribution arcade</h3>")
    end = readme.index("<details>", start)
    section = readme[start:end]
    picture = section[section.index("<picture>") : section.index("</picture>") + 10]
    alternative = section.replace(
        "<h3>03 / Contribution arcade</h3>",
        '<h3 id="scene">03 / Contribution galaxy</h3>',
    ).replace("/pacman/calendar-", "/galaxy/")
    alt = "365 daily contribution stars. Rings mark inactive dates. Larger stars show more activity."
    alternative = (
        alternative[: alternative.index('alt="')] + f'alt="{alt}"></picture></p>'
    )
    page = SHELL.replace(
        '<base href="../">',
        '<base href="/preview/"><meta name="robots" content="noindex,nofollow">',
    )
    page = page.replace("</style>", STYLE + "</style>")
    page = page.replace("<label>Theme ", CONTROLS + "<label><span>Theme</span>")
    page = page.replace("__README__", readme[:start] + alternative + readme[end:])
    page = page.replace(
        "<script>", '<template id="arcade">' + picture + "</template><script>"
    )
    page = page[: page.index("const themed")] + SWITCH + "</script></body></html>\n"
    page = page.replace(SERVICE + "/", "/")
    images = StaticImages()
    images.feed(page)
    destination.mkdir(exist_ok=True, parents=True)
    for relative in images.files:
        dest = destination / relative
        dest.parent.mkdir(exist_ok=True, parents=True)
        copyfile(ROOT / relative, dest)
    (destination / "index.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
