/* No background geolocation, storage of user positions, or automatic discovery. */
document.addEventListener('DOMContentLoaded', () => {
    const configElement = document.getElementById('map-config');
    if (!configElement) return;
    const config = JSON.parse(configElement.textContent);
    const listElement = document.getElementById('list-map');
    const nearbyElement = document.getElementById('nearby-map');
    if (!listElement && !nearbyElement) return;
    if (typeof L === 'undefined') {
        document.querySelectorAll('.map-notice').forEach(el => el.textContent = 'The map could not be loaded. Lists are still available.');
        return;
    }

    function makeMap(element) {
        const map = L.map(element, {
            scrollWheelZoom: false
        }).setView([43, 5], 5);
        const tiles = L.tileLayer(config.tile_url, {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
            referrerPolicy: 'strict-origin-when-cross-origin'
        }).addTo(map);
        tiles.on('tileerror', () => {
            element.parentElement.querySelector('.map-notice').textContent = 'The map background is unavailable. Check your connection; markers and lists remain available.';
        });
        L.control.scale({
            imperial: false
        }).addTo(map);
        return map;
    }

    function addPoint(group, item) {
        const box = document.createElement('div');
        const title = document.createElement('strong');
        title.textContent = item.name;
        box.append(title);
        const address = document.createElement('p');
        address.textContent = [item.address, item.city, item.country].filter(Boolean).join(' · ');
        box.append(address);
        if (item.distance_km !== undefined) {
            const distance = document.createElement('p');
            distance.textContent = item.distance_km.toLocaleString('en-GB', {
                maximumFractionDigits: 2
            }) + ' km straight-line distance';
            box.append(distance);
        }
        if (item.url) {
            const link = document.createElement('a');
            link.href = item.url;
            link.textContent = item.kind === 'candidate' ? 'Review store →' : 'Open store →';
            box.append(link);
        }
        return L.circleMarker([item.lat, item.lon], {
            radius: 8,
            color: item.kind === 'candidate' ? '#ffc979' : '#7de1bd',
            fillOpacity: 0.85,
            weight: 2,
            bubblingMouseEvents: false
        }).addTo(group).bindPopup(box);
    }
    if (listElement) {
        const map = makeMap(listElement);
        const data = JSON.parse(document.getElementById('list-map-points').textContent);
        const markers = L.featureGroup().addTo(map);
        data.forEach(item => addPoint(markers, item));
        if (data.length) map.fitBounds(markers.getBounds(), {
            padding: [30, 30],
            maxZoom: 15
        });
        else listElement.parentElement.querySelector('.map-notice').textContent = 'No coordinates available for the records on this page.';
    }
    if (!nearbyElement) return;
    const map = makeMap(nearbyElement);
    const results = L.featureGroup().addTo(map);
    const form = document.getElementById('nearby-form');
    const latInput = document.getElementById('origin-lat');
    const lonInput = document.getElementById('origin-lon');
    const locStatus = document.getElementById('location-status');
    const resultStatus = document.getElementById('nearby-status');
    const rows = document.getElementById('nearby-rows');
    const reviewLink = document.getElementById('nearby-review-link');
    const submit = document.getElementById('nearby-submit');
    let origin = null,
        circle = null,
        revision = 0,
        locating = false,
        busy = false;

    function clearResults() {
        revision++;
        results.clearLayers();
        rows.replaceChildren();
        reviewLink.hidden = true;
        resultStatus.textContent = 'Filters or origin changed. Click Search this radius to update results.';
    }

    function validOrigin() {
        if (!latInput.value || !lonInput.value) return false;
        const lat = Number(latInput.value),
            lon = Number(lonInput.value);
        return Number.isFinite(lat) && Number.isFinite(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180;
    }

    function setOrigin(lat, lon, description, pan = true) {
        latInput.value = lat.toFixed(7);
        lonInput.value = lon.toFixed(7);
        if (origin) map.removeLayer(origin);
        if (circle) map.removeLayer(circle);
        origin = L.circleMarker([lat, lon], {
            radius: 9,
            color: '#9dc7ff',
            fillColor: '#357cdd',
            fillOpacity: 1,
            bubblingMouseEvents: false
        }).addTo(map).bindPopup('Selected starting point');
        const radius = Number(form.elements.radius.value);
        if (Number.isFinite(radius) && radius >= 1 && radius <= 100) circle = L.circle([lat, lon], {
            radius: radius * 1000,
            color: '#739bd5',
            weight: 1,
            fillOpacity: 0.04,
            interactive: false
        }).addTo(map);
        if (pan) map.setView([lat, lon], 12);
        locStatus.textContent = description;
        clearResults();
    }
    map.on('click', event => setOrigin(event.latlng.lat, event.latlng.lng, 'Point adjusted manually. Click Search this radius.', false));
    [latInput, lonInput].forEach(input => input.addEventListener('change', () => {
        if (validOrigin()) setOrigin(Number(latInput.value), Number(lonInput.value), 'Coordinates adjusted manually.');
        else clearResults();
    }));
    form.addEventListener('change', event => {
        if (event.target === latInput || event.target === lonInput) return;
        if (event.target.name === 'radius' && validOrigin()) setOrigin(Number(latInput.value), Number(lonInput.value), 'Radius changed. Click Search this radius.', false);
        else clearResults();
    });
    document.querySelectorAll('[data-preset]').forEach(b => b.addEventListener('click', clearResults));
    const locateButton = document.getElementById('use-location');
    locateButton.addEventListener('click', () => {
        if (locating) return;
        if (!navigator.geolocation) {
            locStatus.textContent = 'Location is unavailable. Click the map or enter coordinates.';
            return;
        }
        locating = true;
        const expected = revision;
        locStatus.textContent = 'Waiting for browser permission and location…';
        navigator.geolocation.getCurrentPosition(position => {
            locating = false;
            if (revision !== expected) {
                locStatus.textContent = 'The point changed while location was being retrieved. Your selected point was kept.';
                return;
            }
            const c = position.coords;
            setOrigin(c.latitude, c.longitude, 'Location retrieved. Reported accuracy: ' + Math.round(c.accuracy) + ' m. Check and adjust the point if needed.');
        }, error => {
            locating = false;
            const descriptions = {
                1: 'Location permission denied.',
                2: 'The browser could not determine your location.',
                3: 'Location retrieval timed out.'
            };
            locStatus.textContent = (descriptions[error.code] || 'Could not retrieve your location.') + ' Click the map or enter coordinates.';
        }, {
            enableHighAccuracy: true,
            timeout: 15000,
            maximumAge: 60000
        });
    });
    if (new URLSearchParams(location.search).get('locate') === '1') locateButton.click();
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (busy) return;
        if (!validOrigin()) {
            locStatus.textContent = 'Select a valid point on the map.';
            return;
        }
        if (!form.querySelector('[name=categories]:checked')) {
            resultStatus.textContent = 'Select at least one category.';
            return;
        }
        const current = revision;
        const payload = new FormData(form);
        busy = true;
        submit.disabled = true;
        resultStatus.textContent = 'Searching Geoapify… Please wait without submitting again.';
        try {
            const response = await fetch(form.action, {
                method: 'POST',
                body: payload,
                headers: {
                    'X-CSRFToken': payload.get('csrfmiddlewaretoken')
                }
            });
            const data = await response.json();
            if (current !== revision) return;
            if (!response.ok) throw new Error(data.error || 'Could not complete the search.');
            results.clearLayers();
            rows.replaceChildren();
            data.items.forEach(item => {
                const marker = addPoint(results, item);
                const tr = document.createElement('tr');
                [item.name, [item.address, item.city].filter(Boolean).join(' · ') || 'Missing address', item.distance_km.toLocaleString('en-GB', {
                    maximumFractionDigits: 2
                }) + ' km', item.email || 'Missing email'].forEach(value => {
                    const td = document.createElement('td');
                    td.textContent = value;
                    tr.append(td);
                });
                const actions = document.createElement('td');
                const focus = document.createElement('button');
                focus.type = 'button';
                focus.className = 'small';
                focus.textContent = 'Show on map';
                focus.addEventListener('click', () => {
                    map.setView(marker.getLatLng(), 16);
                    marker.openPopup();
                });
                actions.append(focus);
                const link = document.createElement('a');
                link.href = item.url;
                link.textContent = item.kind === 'candidate' ? ' Review →' : ' Open →';
                actions.append(link);
                tr.append(actions);
                rows.append(tr);
            });
            resultStatus.textContent = data.items.length + ' store(s), nearest first.' + (data.missing_coordinates ? ' ' + data.missing_coordinates + ' matching store(s) have no coordinates and could not be compared.' : '') + (payload.get('mode') === 'new' ? ' Approved and discarded records do not reappear in this queue.' : '') + (data.warning ? ' ' + data.warning : '');
            if (data.run_url) {
                reviewLink.href = data.run_url;
                reviewLink.hidden = false;
            } else reviewLink.hidden = true;
        } catch (error) {
            if (current === revision) resultStatus.textContent = error.message === 'Unexpected token' ? 'Session expired. Sign in again.' : error.message;
        } finally {
            busy = false;
            submit.disabled = false;
        }
    });
});
