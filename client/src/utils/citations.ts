export type AnswerPart = { kind: "text"; text: string } | {
  kind: "cite";
  numbers: number[];
};
const CITATION = /\[(\d{1,3}(?:\s*[,;]\s*\d{1,3})*)\]/g;

export function splitCitations(text: string): AnswerPart[] {
  const parts: AnswerPart[] = [];
  let last = 0;

  for (const match of text.matchAll(CITATION)) {
    if (match.index > last) {
      parts.push({ kind: "text", text: text.slice(last, match.index) });
    }
    parts.push({
      kind: "cite",
      numbers: (match[1] ?? "").split(/[,;]/).map(Number),
    });
    last = match.index + match[0].length;
  }

  if (last < text.length) {
    parts.push({ kind: "text", text: text.slice(last) });
  }

  return parts;
}
