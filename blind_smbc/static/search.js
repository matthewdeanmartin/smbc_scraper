// Search as an enhancement. Without JavaScript the form goes to a web search instead.
const LIMIT = 50;
const form = document.getElementById('search-form');
const input = document.getElementById('search-input');
const status = document.getElementById('search-status');
const results = document.getElementById('results');
let index;

async function load() {
    if (!index) {
        status.textContent = 'Loading the search index.';
        const comics = await (await fetch('search_index.json')).json();
        index = comics.map(comic => ({ ...comic, haystack: `${comic.title}\n${comic.text}`.toLowerCase() }));
    }
    return index;
}

async function search(query) {
    results.replaceChildren();
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) {
        status.textContent = '';
        return;
    }
    let matches;
    try {
        matches = (await load()).filter(comic => words.every(word => comic.haystack.includes(word)));
    } catch {
        status.textContent = 'The search index could not be loaded. Try again, or browse the archive.';
        return;
    }
    const count = matches.length === 1 ? '1 comic' : `${matches.length} comics`;
    status.textContent = `${count} found for “${query}”.`
        + (matches.length > LIMIT ? ` Showing the newest ${LIMIT}.` : '');
    for (const comic of matches.slice(0, LIMIT)) {
        const item = document.createElement('li');
        const link = document.createElement('a');
        link.href = `comics/${encodeURIComponent(comic.slug)}.html`;
        link.textContent = comic.title;
        item.append(link, ` ${comic.date}`);
        results.append(item);
    }
    document.title = `${query} - Search - SMBC for the Blind`;
}

form.addEventListener('submit', event => {
    event.preventDefault();
    const query = input.value.trim();
    history.replaceState(null, '', query ? `?q=${encodeURIComponent(query)}` : location.pathname);
    search(query);
});

const first = new URLSearchParams(location.search).get('q');
if (first) {
    input.value = first;
    search(first);
}
