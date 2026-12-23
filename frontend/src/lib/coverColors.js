// Undyed binder's board, for a book without a cover.
export const PLAIN_BINDING = { cloth: "rgb(190, 194, 188)", band: "rgb(120, 126, 120)", ink: "#1d2724" };

const css = ([r, g, b]) => `rgb(${r}, ${g}, ${b})`;

function luminance(rgb) {
  const [r, g, b] = rgb.map((value) => {
    const channel = value / 255;
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

/**
 * Two colours from a cover's RGBA pixels: the one that covers most of it for the cloth, and the
 * most present one that stands apart from it for the bands.
 */
export function pickColors(pixels) {
  const bins = new Map();
  for (let i = 0; i < pixels.length; i += 4) {
    const rgb = [pixels[i], pixels[i + 1], pixels[i + 2]];
    const key = rgb.map((value) => value >> 5).join();
    const bin = bins.get(key) || { count: 0, sum: [0, 0, 0] };
    bin.count += 1;
    rgb.forEach((value, channel) => { bin.sum[channel] += value; });
    bins.set(key, bin);
  }
  const ranked = [...bins.values()]
    .map(({ count, sum }) => {
      const rgb = sum.map((value) => Math.round(value / count));
      const saturation = (Math.max(...rgb) - Math.min(...rgb)) / 255;
      // Near-black shadows and near-white paper only win when there is nothing else.
      const extreme = Math.max(...rgb) < 45 || Math.min(...rgb) > 225 ? 0.3 : 1;
      return { rgb, score: count * (0.35 + 1.5 * saturation) * extreme };
    })
    .sort((a, b) => b.score - a.score);
  if (!ranked.length) return PLAIN_BINDING;

  const cloth = ranked[0].rgb;
  const ink = luminance(cloth) > 0.18 ? "#14191a" : "#ffffff";
  const band = ranked.find(({ rgb }) => distance(rgb, cloth) > 90)?.rgb;
  return { cloth: css(cloth), band: band ? css(band) : ink, ink };
}

/** Load a cover and read its colours; rejects if the image cannot be loaded or read. */
export async function readCover(url) {
  const image = new Image();
  image.crossOrigin = "anonymous"; // Open Library allows it; without it the canvas is unreadable
  image.src = url;
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = 32;
  canvas.height = 48;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  context.drawImage(image, 0, 0, 32, 48);
  return pickColors(context.getImageData(0, 0, 32, 48).data);
}
