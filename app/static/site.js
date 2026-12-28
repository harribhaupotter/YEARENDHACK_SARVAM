// The bar at the top of every testing page, so each tool is one click away from the others.
const PAGES = [['/tests', 'Testing room'], ['/narrate', 'Repair a story'], ['/voice-tests', 'Voice tests'], ['/lab', 'Stress tests'], ['/arena', 'Arena'], ['/chupke/findings', 'Whispers'], ['/breaks', 'What breaks'], ['/read', 'Read a page']];
const bar = document.createElement('header'), nav = document.createElement('nav'), here = location.pathname;
bar.className = 'site'; nav.setAttribute('aria-label', 'Site');
const link = (href, text, cls) => { const a = document.createElement('a'); a.href = href; a.textContent = text; if (cls) a.className = cls; if (here === href || (href === '/lab' && here.startsWith('/lab/'))) a.setAttribute('aria-current', 'page'); return a; };
nav.append(...PAGES.map(([href, text]) => link(href, text)));
bar.append(link('/', 'TTS-Fuzz', 'brand'), nav, link('/chupke', 'Play', 'play'));
document.body.prepend(bar);
