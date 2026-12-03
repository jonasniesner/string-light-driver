// Build-time markup for docs prose (no layout shift from client-side wrapping):
//  - code blocks get a header with the language and a copy button
//  - tables get a scroll container
//  - h2/h3 get a hover anchor link
const h = (tagName, properties = {}, children = []) => ({ type: 'element', tagName, properties, children });
const t = (value) => ({ type: 'text', value });
const copyIcon = h('svg', { width: 13, height: 13, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.75, ariaHidden: 'true' }, [
  h('rect', { x: 9, y: 9, width: 11, height: 11, rx: 2 }), h('path', { d: 'M5 15V6a2 2 0 0 1 2-2h8' }),
]);
const langNames = { bash: 'Shell', sh: 'Shell', shell: 'Shell', yaml: 'YAML', yml: 'YAML', json: 'JSON', c: 'C', cpp: 'C++', python: 'Python', py: 'Python', ini: 'INI', text: 'Text', plaintext: 'Text' };

export default function rehypeDocs() {
  return (tree) => {
    const walk = (node) => {
      if (!node.children) return;
      node.children = node.children.map((c) => {
        if (c.type !== 'element') { walk(c); return c; }
        if (c.tagName === 'pre' && !c.properties?.dataWrapped) {
          c.properties = { ...c.properties, dataWrapped: true };
          const code = c.children.find((x) => x.tagName === 'code');
          const cls = [...(code?.properties?.className ?? []), ...(c.properties.className ?? [])].join(' ');
          const lang = c.properties.dataLanguage || (cls.match(/language-(\S+)/) || [])[1] || 'text';
          return h('div', { className: ['code'] }, [
            h('div', { className: ['code-head'] }, [
              h('span', { className: ['label'] }, [t(langNames[lang] ?? lang)]),
              h('button', { type: 'button', className: ['copy'], dataCopy: true, ariaLabel: 'Copy code' }, [copyIcon, h('span', {}, [t('Copy')])]),
            ]),
            c,
          ]);
        }
        if (c.tagName === 'table') return h('div', { className: ['table-wrap'], tabIndex: 0, role: 'region', ariaLabel: 'Table' }, [c]);
        if ((c.tagName === 'h2' || c.tagName === 'h3') && c.properties?.id) {
          c.children = [...c.children, h('a', { className: ['anchor'], href: `#${c.properties.id}`, ariaLabel: 'Link to this section' }, [t('#')])];
          return c;
        }
        walk(c);
        return c;
      });
    };
    walk(tree);
  };
}
