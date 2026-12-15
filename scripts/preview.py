"""Build a self-contained preview shell around the exact README body."""

from svg import ROOT, write_asset
from timeline import VARIANTS, timeline

SERVICE = "https://midnight-md-suleiman.netlify.app"

SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark"><base href="../"><title>MIDNIGHT · Suleiman</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#0d1117);--fg:light-dark(#1f2328,#e6edf3);
--line:light-dark(#d1d9e0,#30363d);--dim:light-dark(#59636e,#9198a1);--muted:light-dark(#f6f8fa,#101620)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif}
main{max-width:944px;margin:32px auto 64px;border:1px solid var(--line);border-radius:9px;overflow:hidden}
header{height:44px;background:var(--muted);border-bottom:1px solid var(--line);display:flex;align-items:center;
justify-content:space-between;gap:12px;padding:0 18px;font:12px ui-monospace,Consolas,monospace;color:var(--dim)}
header strong{font-weight:600;color:var(--fg)}select{font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:5px;padding:3px}
article{padding:28px 34px 24px;overflow-wrap:break-word}article h3{font-size:1.25em;line-height:1.25;margin:24px 0 16px;font-weight:600}
article p,article details{margin:0 0 16px}article p:last-child{margin-bottom:0}
article img{max-width:100%;height:auto;vertical-align:middle}article a{color:#4493f8;text-decoration:none}
article summary{cursor:pointer}article details[open] summary{margin-bottom:16px}article details p{line-height:1.8}
a:focus-visible,summary:focus-visible,select:focus-visible{outline:2px solid #67b5ff;outline-offset:3px}
@media(max-width:610px){main{margin:0;border:0;border-radius:0}article{padding:18px 16px}header{padding:0 16px}}
</style></head><body>
<main><header><span><strong>md-suleiman</strong> / README.md</span>
<label>Theme <select aria-label="Preview theme"><option value="auto">System</option><option value="dark">Dark</option><option value="light">Light</option></select></label>
</header><article aria-label="GitHub profile README">
__README__
</article></main>
<script>
const picker = document.querySelector('select');
const themed = Array.from(document.querySelectorAll('source[media*="prefers-color-scheme"]'), source => [source,source.media]);
picker.addEventListener('change', () => {
  const theme = picker.value;
  document.documentElement.style.colorScheme = theme === 'auto' ? 'light dark' : theme;
  for (const [source, media] of themed) {
    source.media = theme === 'auto' ? media : media.replace(/\\(prefers-color-scheme: dark\\)/g,theme === 'dark' ? '(min-width: 0px)' : '(max-width: 0px)');
  }
});
</script></body></html>
"""


def preview():
    readme = (ROOT / "README.md").read_text(encoding="utf8").rstrip()
    # Keep the local file preview usable with no network connection.
    readme = readme.replace(SERVICE + "/galaxy/", "preview/galaxy/")
    for attr in ("src", "srcset"):
        readme = readme.replace(f'{attr}="{SERVICE}/', f'{attr}="assets/')
    return SHELL.replace("__README__", readme)


if __name__ == "__main__":
    snapshot = (ROOT / "data/profile.json").read_bytes()
    for name, args in VARIANTS.items():
        dest = "preview/galaxy/" + name.removeprefix("galaxy-")
        write_asset(dest, timeline(snapshot, *args).decode())
    write_asset("preview/index.html", preview())
