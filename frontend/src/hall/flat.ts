/** The CSS transform that lays a flat thing of this size with its corners on these four points, clockwise from the top left. */
export function matrixTo(width: number, height: number, corners: [number, number][]): string {
  const rows: number[][] = [];
  [[0, 0], [width, 0], [width, height], [0, height]].forEach(([u, v], i) => {
    const [x, y] = corners[i];
    rows.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x], [0, 0, 0, u, v, 1, -u * y, -v * y, y]);
  });
  // Eight equations for eight numbers.
  for (let i = 0; i < 8; i++) {
    let best = i;
    for (let k = i; k < 8; k++) if (Math.abs(rows[k][i]) > Math.abs(rows[best][i])) best = k;
    [rows[i], rows[best]] = [rows[best], rows[i]];
    rows.forEach((row, k) => {
      if (k === i) return;
      const times = row[i] / rows[i][i];
      for (let q = i; q < 9; q++) row[q] -= times * rows[i][q];
    });
  }
  const [a, b, c, d, e, f, g, h] = rows.map((row, i) => row[8] / row[i]);
  return `matrix3d(${[a, d, 0, g, b, e, 0, h, 0, 0, 1, 0, c, f, 0, 1].map((one) => +one.toFixed(7)).join()})`;
}
