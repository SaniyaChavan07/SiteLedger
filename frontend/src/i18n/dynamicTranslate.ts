import { translateTextBatch } from '../api/translateApi';

const originals = new WeakMap<Text, string>();
const translated = new WeakMap<Text, string>();
const dynamicNodes = new Set<Text>();
let active = false;
let observer: MutationObserver | null = null;

function shouldTranslate(node: Text): boolean {
  const parent = node.parentElement;
  if (!parent) return false;
  if (parent.closest('script, style, textarea, input, [contenteditable="true"], .topbar__lang-toggle')) return false;
  const text = node.textContent?.trim() ?? '';
  return Boolean(text) && !/[\u0900-\u097F]/.test(text);
}

async function translateNodes(nodes: Text[], target: 'en' | 'mr') {
  if (!nodes.length) return;
  const source = target === 'mr' ? 'en' : 'mr';
  const texts = nodes.map((node) => originals.get(node) ?? node.textContent ?? '');
  const response = await translateTextBatch(texts, source, target);
  response.translated.forEach((text, index) => {
    const node = nodes[index];
    translated.set(node, text);
    dynamicNodes.add(node);
    node.textContent = text;
  });
}

function collectTextNodes(root: Node = document.body): Text[] {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  let node: Text | null;
  while ((node = walker.nextNode() as Text | null)) {
    if (shouldTranslate(node)) nodes.push(node);
  }
  return nodes;
}

export async function setDynamicLanguage(language: 'en' | 'mr') {
  if (language === 'mr') {
    active = true;
    const nodes = collectTextNodes();
    nodes.forEach((node) => {
      if (!originals.has(node)) originals.set(node, node.textContent ?? '');
    });
    await translateNodes(nodes, 'mr');
  } else {
    active = false;
    dynamicNodes.forEach((node) => {
      const original = originals.get(node);
      if (original !== undefined) node.textContent = original;
    });
  }
}

export function startDynamicTranslation() {
  if (observer) return;
  observer = new MutationObserver(() => {
    if (!active) return;
    const nodes = collectTextNodes().filter((node) => !translated.has(node));
    nodes.forEach((node) => {
      if (!originals.has(node)) originals.set(node, node.textContent ?? '');
    });
    if (nodes.length) void translateNodes(nodes, 'mr');
  });
  observer.observe(document.body, { childList: true, subtree: true, characterData: true });
}
