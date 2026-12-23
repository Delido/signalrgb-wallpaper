// The sources under test, as single strings. The bridge is split over
// wallpaper_bridge/app/; tests that assert on its source should not care
// which file a piece lives in.
import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const REPO = join(dirname(fileURLToPath(import.meta.url)), "..");
const DIR = join(REPO, "wallpaper_bridge");
const read = (...p) => readFileSync(join(DIR, ...p), "utf8").replace(/\r\n/g, "\n");

export function bridgeSource() {
  const app = readdirSync(join(DIR, "app")).filter(f => f.endsWith(".py")).sort();
  return [...app.map(f => read("app", f)), read("bridge.py")].join("\n\n");
}

/** SCREEN_SETTINGS as the bridge sees it: { key: { default, settable,
 *  preset, look, hardware, mirrored, section } }. */
export function screenSettings() {
  const py = process.env.TEST_PYTHON || (process.platform === "win32" ? "python" : "python3");
  const code = "import json, dataclasses, app.schema as s;" +
    "print(json.dumps({k: dataclasses.asdict(v) for k, v in s.SCREEN_SETTINGS.items()}))";
  return JSON.parse(execFileSync(py, ["-c", code], { cwd: DIR, encoding: "utf8" }));
}

/** configurator.html or builder.html as one document again: its /ui/
 *  styles and scripts put back inline, as one <style> and one <script>. */
export function pageSource(name) {
  const ui = (href) => read("ui", ...href.split("/"));
  let html = read(name + ".html");
  const css = [], js = [];
  html = html.replace(/<link rel="stylesheet" href="\/ui\/([^"]+)">\n/g, (_, f) => (css.push(ui(f)), css.length === 1 ? "@CSS@\n" : ""));
  html = html.replace(/<script src="\/ui\/([^"]+)"><\/script>\n/g, (_, f) => (js.push(ui(f)), js.length === 1 ? "@JS@\n" : ""));
  return html.replace("@CSS@", () => `<style>\n${css.join("\n")}</style>`)
    .replace("@JS@", () => `<script>\n"use strict";\n${js.join("\n").replaceAll('"use strict";\n', "")}</script>`);
}
