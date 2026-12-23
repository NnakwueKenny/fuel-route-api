const map = L.map("map", { zoomSnap: 0.25 }).setView([39, -97], 4.5);
map.attributionControl.setPrefix("");

L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution:
    '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, ' +
    'routing by <a href="https://project-osrm.org/">OSRM</a>. ' +
    '<a href="https://www.openstreetmap.org/fixthemap">Fix the map</a>',
}).addTo(map);

const data = document.getElementById("trip");
if (data) drawTrip(JSON.parse(data.textContent));

function drawTrip(trip) {
  // A dark line on a white one, so it reads over any part of the map.
  const line = L.geoJSON(trip.route, { style: { color: "#fff", weight: 8, opacity: 1 } }).addTo(map);
  L.geoJSON(trip.route, { style: { color: "#1d2320", weight: 4, opacity: 1 } }).addTo(map);

  for (const place of [trip.start, trip.finish]) {
    L.circleMarker([place.latitude, place.longitude], {
      radius: 7, color: "#1d2320", weight: 4, opacity: 1, fillColor: "#fff", fillOpacity: 1,
    }).bindPopup(escapeHtml(place.name)).addTo(map);
  }

  const markers = trip.fuel_stops.map((stop) =>
    L.marker([stop.latitude, stop.longitude], {
      icon: L.divIcon({
        className: "",
        html: `<span class="milepost">${Math.round(stop.mile)}</span>`,
        iconSize: [44, 25],
        popupAnchor: [0, -10],
      }),
      title: stop.name,
      alt: `${stop.name}, mile ${Math.round(stop.mile)}`,
    }).bindPopup(popupFor(stop)).addTo(map)
  );

  document.querySelectorAll("[data-stop] button").forEach((button, index) => {
    button.addEventListener("click", () => {
      map.setView(markers[index].getLatLng(), Math.max(map.getZoom(), 8));
      markers[index].openPopup();
    });
  });

  map.fitBounds(line.getBounds(), { padding: [40, 40] });
}

function popupFor(stop) {
  return (
    `<strong>${escapeHtml(stop.name)}</strong><br>` +
    `${stop.gallons.toFixed(1)} gallons at $${stop.price_per_gallon.toFixed(3)}, $${stop.cost.toFixed(2)}`
  );
}

// Names come from the price file and from address lookups, so treat them as text.
function escapeHtml(text) {
  const span = document.createElement("span");
  span.textContent = text;
  return span.innerHTML;
}
