import DOMPurify from "dompurify";
import { marked } from "marked";
import katex from "katex";

const MATH = /\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|(?<![\\$\d])\$(?!\s)[^\n$]+?(?<!\s)\$(?!\d)/g;
function tex(src: string): string {
  const display = src.startsWith("$$") || src.startsWith("\\[");
  const body = src.replace(/^\$\$|\$\$$|^\\\[|\\\]$|^\\\(|\\\)$|^\$|\$$/g, "").trim();
  try { return katex.renderToString(body, { displayMode: display, throwOnError: false, output: "html" }); } catch { return DOMPurify.sanitize(src); }
}
/** Markdown + KaTeX to safe HTML (maths is rendered before markdown touches it). */
export function renderMarkdown(text: string): string {
  const keep: string[] = [];
  const guarded = (text || "").replace(MATH, m => { keep.push(tex(m)); return `@@M${keep.length - 1}@@`; });
  const html = DOMPurify.sanitize(marked.parse(guarded, { breaks: true, async: false }) as string);
  return html.replace(/@@M(\d+)@@/g, (_, i) => keep[+i]);
}
export const stripMd = (t: string) => t.replace(/[*#$\\_`>]/g, "").slice(0, 1500);
