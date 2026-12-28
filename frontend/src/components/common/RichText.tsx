import React from 'react';

/**
 * Safely parses inline Markdown (**bold**, *italic*, `code`) recursively
 * into React elements without using raw HTML / dangerouslySetInnerHTML.
 */
function renderInline(text: string, keyPrefix = 'in'): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let i = 0;
  let buf = '';
  let tokenIdx = 0;

  const flushBuf = () => {
    if (buf) {
      nodes.push(<React.Fragment key={`${keyPrefix}-t-${tokenIdx++}`}>{buf}</React.Fragment>);
      buf = '';
    }
  };

  while (i < text.length) {
    // Inline code (`...`) — never parse formatting inside backticks
    if (text[i] === '`') {
      const end = text.indexOf('`', i + 1);
      if (end !== -1) {
        flushBuf();
        const codeText = text.slice(i + 1, end);
        nodes.push(
          <code
            key={`${keyPrefix}-c-${tokenIdx++}`}
            className="font-mono text-mono-sm bg-surface-container-low border border-outline-variant/60 px-1.5 py-0.5 rounded text-primary break-words"
          >
            {codeText}
          </code>
        );
        i = end + 1;
        continue;
      }
    }

    // Bold (**...**) — recursively parse nested inline code / italics inside
    if (text[i] === '*' && text[i + 1] === '*') {
      const end = text.indexOf('**', i + 2);
      if (end !== -1 && end > i + 2) {
        flushBuf();
        const inner = text.slice(i + 2, end);
        const childKey = `${keyPrefix}-b-${tokenIdx++}`;
        nodes.push(
          <strong key={childKey} className="font-semibold text-on-surface">
            {renderInline(inner, childKey)}
          </strong>
        );
        i = end + 2;
        continue;
      }
    }

    // Italic (*...*) — avoid consuming list markers or standalone asterisks
    if (text[i] === '*' && text[i + 1] !== '*' && text[i + 1] !== ' ') {
      const end = text.indexOf('*', i + 1);
      if (end !== -1 && end > i + 1 && text[end - 1] !== ' ') {
        flushBuf();
        const inner = text.slice(i + 1, end);
        const childKey = `${keyPrefix}-em-${tokenIdx++}`;
        nodes.push(
          <em key={childKey} className="italic">
            {renderInline(inner, childKey)}
          </em>
        );
        i = end + 1;
        continue;
      }
    }

    buf += text[i];
    i += 1;
  }

  flushBuf();
  return nodes;
}

export function RichText({ content }: { content: string }) {
  const blocks: React.ReactNode[] = [];
  const codeParts = content.split(/(```[\s\S]*?```)/g);

  codeParts.forEach((part, blockIdx) => {
    if (part.startsWith('```') && part.endsWith('```')) {
      const inner = part.slice(3, -3).replace(/^[a-zA-Z0-9_-]*\n/, '');
      blocks.push(
        <pre
          key={`code-${blockIdx}`}
          className="my-2 overflow-x-auto rounded-md bg-graphite text-pure-white p-3 font-mono text-mono-sm leading-relaxed"
        >
          <code>{inner.trimEnd()}</code>
        </pre>
      );
      return;
    }

    const lines = part.split('\n');
    let listType: 'ul' | 'ol' | null = null;
    let listItems: string[] = [];

    const flushList = (keySuffix: string) => {
      if (!listType || listItems.length === 0) return;
      const items = listItems.map((li, i) => (
        <li key={i} className="font-body text-body-md text-on-surface leading-relaxed">
          {renderInline(li, `li-${blockIdx}-${keySuffix}-${i}`)}
        </li>
      ));

      if (listType === 'ol') {
        blocks.push(
          <ol key={`ol-${blockIdx}-${keySuffix}`} className="list-decimal pl-5 space-y-1 my-1.5">
            {items}
          </ol>
        );
      } else {
        blocks.push(
          <ul key={`ul-${blockIdx}-${keySuffix}`} className="list-disc pl-5 space-y-1 my-1.5">
            {items}
          </ul>
        );
      }
      listType = null;
      listItems = [];
    };

    lines.forEach((line, lineIdx) => {
      const trimmed = line.trim();
      if (/^[-*]\s+/.test(trimmed)) {
        if (listType && listType !== 'ul') flushList(`${lineIdx}-switch`);
        listType = 'ul';
        listItems.push(trimmed.replace(/^[-*]\s+/, ''));
        return;
      }
      if (/^\d+\.\s+/.test(trimmed)) {
        if (listType && listType !== 'ol') flushList(`${lineIdx}-switch`);
        listType = 'ol';
        listItems.push(trimmed.replace(/^\d+\.\s+/, ''));
        return;
      }
      flushList(String(lineIdx));
      if (!trimmed) return;
      blocks.push(
        <p key={`p-${blockIdx}-${lineIdx}`} className="font-body text-body-md text-on-surface leading-relaxed">
          {renderInline(trimmed, `p-${blockIdx}-${lineIdx}`)}
        </p>
      );
    });

    flushList('end');
  });

  return <div className="flex flex-col gap-1.5">{blocks}</div>;
}
