/* Dependency-free interaction regression tests; not a browser rendering test. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
    constructor() {
        this.value = '';
        this.disabled = false;
        this.events = {};
        this.options = [];
        this.textContent = '';
    }
    addEventListener(name, handler) {
        this.events[name] = handler;
    }
    replaceChildren(...items) {
        this.options = items;
        this.value = '';
    }
    add(item) {
        this.options.push(item);
    }
    get selectedOptions() {
        return this.options.filter(x => x.value === this.value);
    }
    querySelector() {
        return {
            checked: true
        };
    }
}
const ids = ['discovery-form', 'country', 'region', 'city', 'area-status', 'area-selection', 'search-button', 'area-back', 'area-retry', 'area-map', 'map-config', 'search-status'];
const elements = Object.fromEntries(ids.map(id => [id, new Element()]));
elements.country.options = [{
    value: '',
    text: 'Selecione'
}, {
    value: 'IT',
    text: 'Italy'
}, {
    value: 'FR',
    text: 'France'
}];
elements['map-config'].textContent = JSON.stringify({
    tile_url: 'test'
});
const notice = new Element();
let ready, requests = [],
    countryResolver;
const geometry = {
    type: 'Polygon',
    coordinates: [
        [
            [12, 41],
            [13, 41],
            [13, 42],
            [12, 41]
        ]
    ]
};
const countries = [{
    id: 'IT',
    name: 'Italy',
    geometry
}, {
    id: 'FR',
    name: 'France',
    geometry
}];
const provinces = [{
    id: 'rome',
    name: 'Roma',
    geometry
}, {
    id: 'crotone',
    name: 'Crotone',
    geometry
}];
const towns = [{
    id: 'city',
    name: 'Rome municipality',
    geometry
}];
let featureGroups = [],
    shapes = [],
    zooms = 0;

function group() {
    const g = {
        items: [],
        addTo() {
            featureGroups.push(this);
            return this;
        },
        clearLayers() {
            this.items = [];
        },
        getBounds() {
            return {
                isValid: () => this.items.length > 0
            };
        }
    };
    return g;
}
const L = {
    map: () => ({
        setView() {
            return this;
        },
        fitBounds() {
            zooms++;
        }
    }),
    tileLayer: () => ({
        addTo() {
            return this;
        },
        on() {
            return this;
        }
    }),
    control: {
        scale: () => ({
            addTo() {}
        })
    },
    featureGroup: group,
    geoJSON: (f, opts) => {
        const shape = {
            events: {},
            addTo(g) {
                g.items.push(this);
                shapes.push(this);
                return this;
            },
            bindTooltip(el) {
                this.label = el.textContent;
                return this;
            },
            on(n, h) {
                this.events[n] = h;
                return this;
            },
            setStyle() {
                return this;
            }
        };
        return shape;
    }
};
const responses = url => url.includes('countries') ? countries : url.includes('region=') ? towns : provinces;
const context = {
    console,
    URLSearchParams,
    L,
    Option: function(text, value) {
        this.text = text;
        this.value = value;
    },
    document: {
        addEventListener: (_, fn) => ready = fn,
        getElementById: id => elements[id],
        querySelector: () => notice,
        createElement: () => new Element()
    },
    fetch: async url => {
        requests.push(url);
        if (countryResolver && url.includes('country=IT') && !url.includes('region=')) await new Promise(r => countryResolver(r));
        return {
            ok: true,
            headers: {
                get: () => 'application/json'
            },
            json: async () => ({
                items: responses(url)
            })
        };
    }
};
const tick = () => new Promise(resolve => setImmediate(resolve));
(async () => {
    vm.runInNewContext(fs.readFileSync(require('node:path').join(__dirname, '../static/area-map.js'), 'utf8'), context);
    ready();
    await tick();
    assert.equal(requests.length, 1);
    const italy = shapes.find(x => x.label === 'Italy');
    italy.events.mouseover();
    italy.events.mouseout();
    assert.equal(requests.length, 1, 'hover must not request API');
    italy.events.click();
    await tick();
    assert.equal(elements.country.value, 'IT');
    assert.equal(elements.region.options.length, 3);
    assert.equal(elements['search-button'].disabled, true);
    shapes.findLast(x => x.label === 'Roma').events.click();
    await tick();
    assert.equal(elements.region.value, 'rome');
    assert.equal(elements.city.options.length, 2);
    assert.equal(elements['search-button'].disabled, false);
    elements.city.value = 'city';
    elements.city.events.change();
    assert.match(elements['area-selection'].textContent, /Rome municipality/);
    assert.ok(zooms >= 3);
    elements['area-back'].events.click();
    assert.equal(elements.region.value, '');
    assert.equal(elements.city.value, '');
    assert.equal(elements['search-button'].disabled, true);
    // A late Italian response must not replace a newer French selection.
    let release;
    countryResolver = r => {
        release = r;
    };
    elements.country.value = 'IT';
    elements.country.events.change();
    elements.country.value = 'FR';
    elements.country.events.change();
    await tick();
    release();
    await tick();
    assert.equal(elements.country.value, 'FR');
    assert.equal(elements.region.options.length, 3);
    elements['area-back'].events.click();
    assert.equal(elements.country.value, '');
    assert.equal(elements.region.disabled, true);
    console.log('Map interactions passed: polygon click, hover, fields, zoom, back, stale response.');
})().catch(e => {
    console.error(e);
    process.exitCode = 1;
});
