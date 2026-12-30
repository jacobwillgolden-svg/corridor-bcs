import type { Country } from "../countries.ts";

/** A banker's draft of our own: how money went abroad on paper. It lies on the counter for a country whose old money may not be shown, and
 *  takes any sum. Every line is a formula, the words are ours. It has no portrait, no arms and no number, so nobody takes it for money. */

const { sin, cos, PI, max, min, abs, round, hypot } = Math;
type Ctx = CanvasRenderingContext2D;
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const between = (from: number, to: number, x: number) => { const t = min(1, max(0, (x - from) / (to - from))); return t * t * (3 - 2 * t); };

/** [ink, paper, second ink] of each draft. No country's flag, only colours that old engravers printed with. */
type Look = readonly [ink: string, paper: string, second: string];
const LOOKS: Partial<Record<Country, Look>> = {
  Panama: ["#1c3448", "#ece6d2", "#bf6238"],
  Nigeria: ["#6b2413", "#f3dfc4", "#b8552a"], Bhutan: ["#7a3d05", "#f7e6bd", "#c67f16"], Georgia: ["#5c1330", "#f1dcd8", "#a63a55"],
  Israel: ["#173a6b", "#dfe6ea", "#3f74ad"], Pakistan: ["#14494a", "#dbe8df", "#2f8784"], Rwanda: ["#174f6d", "#dcebee", "#3b8fae"],
  Singapore: ["#7d1f22", "#f5dfd3", "#c25046"], "South Africa": ["#5a4308", "#f2e7c4", "#a68220"], "South Korea": ["#3d2a68", "#e5dfec", "#7a5fb0"],
  Turkey: ["#0f4c5c", "#dcebe6", "#2b91a0"], Vietnam: ["#7a1c4b", "#f3dde2", "#b84a80"],
};
const PLAIN: Look = ["#33405a", "#e8e4d6", "#64789c"];

/** Letters of Gloock (Open Font License) that the page's own cut of it lacks, 100 px high, drawn at twice the size. */
const TITLE = "M0 0V-2H0Q7 -2 12 -6Q16 -10 16 -17V-133Q16 -140 12 -144Q7 -148 0 -148H0V-150H59Q76 -150 88 -146Q99 -142 106 -134Q113 -127 113 -116Q113 -105 103 -96Q93 -88 77 -86Q92 -85 103 -80Q114 -75 120 -66Q126 -58 126 -46Q126 -33 118 -22Q111 -12 96 -6Q82 0 62 0ZM47 -87H59Q70 -87 76 -96Q82 -104 82 -117Q82 -131 76 -139Q70 -147 59 -147H47ZM62 -3Q77 -3 86 -14Q94 -25 94 -44Q94 -62 85 -73Q75 -84 59 -84H47V-17Q47 -3 62 -3ZM141 0V-2Q144 -2 148 -6Q152 -9 156 -14Q159 -19 161 -24L214 -153H215L267 -24Q276 -2 287 -2H288V0H224V-2H224Q233 -2 236 -8Q240 -13 236 -23L224 -53H175L164 -25Q161 -16 165 -9Q170 -2 180 -2V0ZM176 -55H223L200 -113ZM429 3 324 -131Q323 -133 321 -134Q319 -136 318 -137V-23Q318 -14 323 -8Q328 -2 337 -2V0H295V-2Q304 -2 309 -8Q314 -14 314 -23V-140Q305 -147 295 -148V-150H347L425 -49V-127Q425 -136 420 -142Q415 -148 406 -148V-150H448V-148Q439 -148 434 -142Q429 -136 429 -127ZM460 0V-2H461Q468 -2 472 -6Q477 -11 477 -18V-132Q477 -139 472 -144Q468 -148 461 -148H460V-150H521V-148H521Q513 -148 509 -144Q505 -139 505 -132V-82L556 -129Q564 -136 564 -142Q564 -148 555 -148H555V-150H597V-148Q593 -148 588 -146Q582 -145 577 -142Q571 -140 567 -136L525 -97L596 -12Q600 -8 604 -5Q608 -2 612 -2V0H553V-2Q561 -2 563 -5Q565 -9 561 -14L505 -81V-18Q505 -11 509 -6Q513 -2 521 -2H521V0ZM622 0 622 -2H623Q630 -2 634 -6Q639 -10 639 -17V-132Q639 -139 634 -144Q630 -148 623 -148L622 -150H730L736 -110H734Q728 -147 686 -147H669V-90H687Q697 -90 703 -96Q709 -102 709 -112H711V-63H709Q709 -73 703 -80Q696 -87 685 -87H669V-17Q669 -3 683 -3H692Q711 -3 723 -13Q734 -23 737 -44H739L733 0ZM756 0V-2Q763 -2 767 -6Q772 -11 772 -18V-132Q772 -139 767 -144Q763 -148 756 -148V-150H823Q837 -150 848 -145Q858 -140 864 -132Q870 -123 870 -111Q870 -97 861 -86Q852 -76 837 -74Q840 -73 845 -68Q850 -63 854 -55L879 -12Q882 -7 886 -5Q890 -2 895 -2V0H853Q850 -5 847 -10Q844 -15 842 -20L822 -56Q818 -63 816 -66Q813 -70 811 -71Q808 -73 805 -73H803V-18Q803 -11 807 -6Q811 -2 819 -2H819V0ZM803 -75H813Q826 -75 834 -85Q841 -95 841 -111Q841 -128 834 -138Q826 -147 814 -147H803ZM915 -107 914 -109Q918 -112 921 -114Q924 -116 926 -118Q929 -122 929 -126Q929 -130 926 -132Q923 -134 920 -135Q916 -136 913 -139Q910 -142 910 -148Q910 -154 914 -159Q918 -163 925 -163Q933 -163 937 -158Q942 -152 942 -143Q942 -133 936 -125Q930 -117 915 -107ZM1009 3Q1004 3 1000 2Q997 2 994 1Q991 1 986 0Q981 0 973 0L966 -52H969Q972 -27 982 -14Q993 -1 1010 -1Q1022 -1 1030 -8Q1038 -15 1038 -26Q1038 -31 1036 -35Q1035 -40 1031 -45Q1027 -50 1020 -56Q1013 -61 1004 -69L995 -75Q980 -86 975 -95Q969 -104 969 -115Q969 -133 982 -143Q995 -153 1016 -153Q1021 -153 1024 -152Q1028 -152 1031 -151Q1034 -151 1038 -150Q1042 -150 1049 -150L1051 -110H1049Q1046 -128 1037 -139Q1028 -150 1015 -150Q1005 -150 1000 -144Q994 -139 994 -130Q994 -122 1000 -115Q1005 -108 1017 -99L1026 -92Q1039 -83 1047 -74Q1054 -66 1058 -59Q1061 -51 1061 -43Q1061 -29 1055 -19Q1048 -9 1036 -3Q1025 2 1009 3ZM1135 0V-2Q1142 -2 1147 -6Q1151 -10 1151 -17V-133Q1151 -140 1146 -144Q1142 -148 1135 -148V-150H1199Q1228 -150 1249 -142Q1270 -133 1281 -116Q1293 -99 1293 -75Q1293 -50 1281 -34Q1269 -17 1248 -8Q1227 0 1199 0ZM1196 -3H1199Q1217 -3 1231 -11Q1244 -19 1251 -35Q1259 -51 1259 -75Q1259 -99 1251 -115Q1244 -131 1231 -139Q1217 -147 1199 -147H1182V-17Q1182 -10 1185 -6Q1188 -3 1196 -3ZM1314 0V-2Q1321 -2 1326 -6Q1330 -11 1330 -18V-132Q1330 -139 1326 -144Q1321 -148 1314 -148V-150H1381Q1395 -150 1406 -145Q1417 -140 1423 -132Q1429 -123 1429 -111Q1429 -97 1420 -86Q1411 -76 1395 -74Q1399 -73 1403 -68Q1408 -63 1412 -55L1438 -12Q1440 -7 1444 -5Q1448 -2 1453 -2V0H1412Q1409 -5 1406 -10Q1403 -15 1400 -20L1380 -56Q1377 -63 1374 -66Q1372 -70 1369 -71Q1367 -73 1363 -73H1361V-18Q1361 -11 1365 -6Q1370 -2 1377 -2H1377V0ZM1361 -75H1371Q1384 -75 1392 -85Q1400 -95 1400 -111Q1400 -128 1392 -138Q1385 -147 1373 -147H1361ZM1457 0V-2Q1461 -2 1465 -6Q1469 -9 1472 -14Q1476 -19 1477 -24L1530 -153H1532L1584 -24Q1593 -2 1604 -2H1604V0H1540V-2H1541Q1550 -2 1553 -8Q1556 -13 1552 -23L1540 -53H1492L1481 -25Q1477 -16 1482 -9Q1486 -2 1496 -2V0ZM1493 -55H1539L1516 -113ZM1613 0 1613 -2H1614Q1621 -2 1625 -6Q1630 -11 1630 -18V-132Q1630 -139 1625 -144Q1621 -148 1614 -148L1614 -150H1721L1727 -110H1725Q1719 -147 1677 -147H1661V-87H1676Q1686 -87 1692 -94Q1698 -100 1698 -110H1700V-60H1698Q1698 -71 1692 -78Q1685 -85 1674 -85H1661V-16Q1661 -10 1665 -6Q1670 -2 1677 -2L1677 0ZM1778 0 1778 -2H1779Q1786 -2 1790 -6Q1795 -11 1795 -18V-147H1789Q1779 -147 1770 -144Q1760 -141 1753 -133Q1747 -125 1744 -110H1742L1748 -150H1872L1878 -110H1876Q1874 -125 1867 -133Q1860 -141 1850 -144Q1841 -147 1831 -147H1826V-18Q1826 -11 1830 -6Q1834 -2 1842 -2L1842 0Z", TITLE_WIDTH = 1879;
const HOUSE = "M94 3Q68 3 49 -7Q29 -17 18 -34Q7 -52 7 -75Q7 -99 18 -116Q29 -134 49 -143Q69 -153 97 -153Q103 -153 108 -152Q112 -152 116 -151Q120 -151 124 -150Q129 -150 137 -150L143 -110H141Q139 -121 132 -130Q126 -140 116 -145Q106 -150 94 -150Q83 -150 73 -145Q63 -139 56 -129Q49 -119 45 -105Q41 -91 41 -74Q41 -52 48 -35Q55 -19 67 -10Q80 0 97 0Q116 0 128 -12Q141 -23 144 -44H146L140 -1Q131 -1 123 0Q116 1 110 2Q103 3 94 3ZM260 3Q236 3 218 -7Q200 -17 190 -34Q180 -52 180 -75Q180 -98 190 -116Q200 -133 218 -143Q236 -153 260 -153Q284 -153 302 -143Q320 -133 330 -116Q341 -98 341 -75Q341 -52 330 -34Q320 -17 302 -7Q284 3 260 3ZM260 0Q271 0 279 -6Q288 -11 294 -21Q300 -31 303 -45Q307 -58 307 -75Q307 -92 303 -106Q300 -120 294 -130Q288 -139 279 -145Q271 -150 260 -150Q250 -150 241 -145Q233 -139 227 -130Q220 -120 217 -106Q214 -92 214 -75Q214 -58 217 -45Q220 -31 227 -21Q233 -11 241 -6Q250 0 260 0ZM372 0V-2Q379 -2 384 -6Q388 -11 388 -18V-132Q388 -139 384 -144Q379 -148 372 -148V-150H439Q453 -150 464 -145Q475 -140 480 -132Q486 -123 486 -111Q486 -97 477 -86Q468 -76 453 -74Q456 -73 461 -68Q466 -63 470 -55L495 -12Q498 -7 502 -5Q506 -2 511 -2V0H469Q467 -5 464 -10Q460 -15 458 -20L438 -56Q435 -63 432 -66Q430 -70 427 -71Q425 -73 421 -73H419V-18Q419 -11 423 -6Q428 -2 435 -2H435V0ZM419 -75H429Q442 -75 450 -85Q457 -95 457 -111Q457 -128 450 -138Q443 -147 430 -147H419ZM530 0V-2Q537 -2 541 -6Q546 -11 546 -18V-132Q546 -139 541 -144Q537 -148 530 -148V-150H597Q611 -150 622 -145Q632 -140 638 -132Q644 -123 644 -111Q644 -97 635 -86Q626 -76 611 -74Q614 -73 619 -68Q624 -63 628 -55L653 -12Q656 -7 660 -5Q664 -2 669 -2V0H627Q624 -5 621 -10Q618 -15 616 -20L596 -56Q592 -63 590 -66Q587 -70 585 -71Q582 -73 579 -73H577V-18Q577 -11 581 -6Q585 -2 593 -2H593V0ZM577 -75H587Q600 -75 608 -85Q615 -95 615 -111Q615 -128 608 -138Q600 -147 588 -147H577ZM688 0V-2H688Q695 -2 699 -6Q704 -11 704 -18V-132Q704 -139 699 -144Q695 -148 688 -148H688V-150H751V-148H751Q744 -148 739 -144Q735 -139 735 -132V-18Q735 -11 739 -6Q744 -2 751 -2H751V0ZM775 0V-2Q782 -2 787 -6Q791 -10 791 -17V-133Q791 -140 787 -144Q782 -148 775 -148V-150H840Q868 -150 889 -142Q910 -133 921 -116Q933 -99 933 -75Q933 -50 921 -34Q910 -17 889 -8Q868 0 840 0ZM836 -3H840Q858 -3 871 -11Q884 -19 892 -35Q899 -51 899 -75Q899 -99 892 -115Q884 -131 871 -139Q858 -147 840 -147H822V-17Q822 -10 825 -6Q828 -3 836 -3ZM1052 3Q1028 3 1010 -7Q992 -17 982 -34Q972 -52 972 -75Q972 -98 982 -116Q992 -133 1010 -143Q1028 -153 1052 -153Q1076 -153 1094 -143Q1112 -133 1122 -116Q1133 -98 1133 -75Q1133 -52 1122 -34Q1112 -17 1094 -7Q1076 3 1052 3ZM1052 0Q1063 0 1071 -6Q1080 -11 1086 -21Q1092 -31 1095 -45Q1099 -58 1099 -75Q1099 -92 1095 -106Q1092 -120 1086 -130Q1080 -139 1071 -145Q1063 -150 1052 -150Q1042 -150 1033 -145Q1025 -139 1019 -130Q1012 -120 1009 -106Q1006 -92 1006 -75Q1006 -58 1009 -45Q1012 -31 1019 -21Q1025 -11 1033 -6Q1042 0 1052 0ZM1164 0V-2Q1171 -2 1176 -6Q1180 -11 1180 -18V-132Q1180 -139 1176 -144Q1171 -148 1164 -148V-150H1231Q1245 -150 1256 -145Q1267 -140 1272 -132Q1278 -123 1278 -111Q1278 -97 1269 -86Q1260 -76 1245 -74Q1248 -73 1253 -68Q1258 -63 1262 -55L1287 -12Q1290 -7 1294 -5Q1298 -2 1303 -2V0H1261Q1259 -5 1255 -10Q1252 -15 1250 -20L1230 -56Q1227 -63 1224 -66Q1222 -70 1219 -71Q1217 -73 1213 -73H1211V-18Q1211 -11 1215 -6Q1220 -2 1227 -2H1227V0ZM1211 -75H1221Q1234 -75 1242 -85Q1249 -95 1249 -111Q1249 -128 1242 -138Q1235 -147 1222 -147H1211Z", HOUSE_WIDTH = 1298;

const W = 1320, H = 540;
const LEFT = 58; // The strip where it was cut from its counterfoil, in a wave: how a draft was made, and no banknote.
const cutAt = (v: number) => (24 + 13 * sin(v * 2 * PI * 4.5 + 0.6)) / W;

const MID = (LEFT + W - 16) / 2;
const canvas = (width: number, height: number) => Object.assign(document.createElement("canvas"), { width: round(width), height: round(height) });

function curve(g: Ctx, steps: number, at: (t: number) => readonly [number, number]) {
  g.beginPath();
  for (let i = 0; i <= steps; i++) g.lineTo(...at(i / steps));
  g.stroke();
}

/** Nested curves, woven by turning one half left and the other right. */
function rosette(g: Ctx, x: number, y: number, radius: number, petals: number) {
  for (const [inner, outer, k, many, twist, petal] of [[0.7, 0.97, petals, 9, 3.2, 0.06], [0.24, 0.62, petals / 2, 9, 3, 0.13]] as const) {
    for (const way of [1, -1]) for (let j = 0; j < many; j++) {
      const q = j / (many - 1);
      curve(g, k * 18, (t) => {
        const a = t * 2 * PI, r = radius * mix(inner, outer, q) * (1 + petal * (0.25 + 0.75 * q) * cos(k * a + way * twist * q));
        return [x + r * cos(a), y + r * sin(a)];
      });
    }
  }
}

/** A plaited band all round, on a dark ground: the lines are left white, as an engraver does it. */
function border(g: Ctx, [ink, paper]: Look) {
  const band = 46, at = 16, left = LEFT;
  g.fillStyle = ink;
  g.beginPath();
  g.rect(left, at, W - left - at, H - 2 * at);
  g.rect(left + band, at + band, W - left - at - 2 * band, H - 2 * (at + band));
  g.fill("evenodd");
  g.strokeStyle = paper;
  g.lineWidth = 2.2;
  const mid = at + band / 2, first = left + band / 2, across = W - mid - first, down = H - 2 * mid;
  for (const [x, y, dx, dy, long] of [[first, mid, 1, 0, across], [first, H - mid, 1, 0, across], [first, mid, 0, 1, down], [W - mid, mid, 0, 1, down]]) {
    const turns = round(long / 46);
    for (let j = 0; j < 6; j++) curve(g, long / 3, (t) => {
      const off = 16.5 * sin(t * turns * PI + (j * PI) / 6);
      return [x + dx * t * long + dy * off, y + dy * t * long + dx * off];
    });
  }
  for (const x of [first, W - mid]) for (const y of [mid, H - mid]) {
    g.fillStyle = paper;
    g.beginPath(); g.arc(x, y, 38, 0, 7); g.fill();
    g.fillStyle = ink;
    g.beginPath(); g.arc(x, y, 34, 0, 7); g.fill();
    g.lineWidth = 1.5;
    for (let j = 0; j < 12; j++) { g.beginPath(); g.arc(x + 14.5 * cos((j * PI) / 6), y + 14.5 * sin((j * PI) / 6), 14.5, 0, 7); g.stroke(); }
  }
  g.strokeStyle = ink;
  g.lineWidth = 2;
  g.strokeRect(left + band + 7, at + band + 7, W - left - at - 2 * (band + 7), H - 2 * (at + band + 7));
  // The scrollwork that the cut goes through.
  g.lineWidth = 2.4;
  for (let j = 0; j < 7; j++) curve(g, 200, (t) => [27 + 19 * sin(t * 8 * PI + (j * 2 * PI) / 7), t * H]);
}

/** The sum as an engraver cuts it: a hatched side in the shadow, an outline, rows inside that swell and thin. */
function engrave(to: Ctx, words: string, x: number, base: number, size: number, [ink, paper]: Look) {
  const deep = size * 0.075;
  const sheet = (draw: (g: Ctx) => void) => {
    const g = canvas(W, H).getContext("2d")!;
    Object.assign(g, { font: `400 ${size}px Gloock`, textAlign: "center", lineJoin: "round", fillStyle: ink, strokeStyle: ink });
    draw(g);
    to.drawImage(g.canvas, 0, 0);
  };
  sheet((g) => { // The waves end before the figures.
    g.fillStyle = g.strokeStyle = paper;
    g.lineWidth = size * 0.13;
    for (let i = 0; i <= deep; i += 2) g.strokeText(words, x + i, base + i * 0.8);
  });
  sheet((g) => {
    for (let i = 0; i <= deep; i += 1) g.fillText(words, x + i, base + i * 0.8);
    g.globalCompositeOperation = "source-atop";
    g.strokeStyle = paper;
    g.lineWidth = 1.6;
    g.beginPath();
    for (let i = -H; i < W + H; i += 5.4) g.moveTo(i, 0), g.lineTo(i - H * 0.5, H);
    g.stroke();
    g.globalCompositeOperation = "destination-out";
    g.lineWidth = size * 0.03;
    g.strokeText(words, x, base);
  });
  sheet((g) => g.fillText(words, x, base));
  sheet((g) => {
    g.fillText(words, x, base);
    g.globalCompositeOperation = "destination-out";
    g.lineWidth = size * 0.055;
    g.strokeText(words, x, base);
    g.globalCompositeOperation = "source-atop";
    g.fillStyle = paper;
    const row = max(4.4, size * 0.034), top = base - size * 0.74;
    for (let y = top; y < base + size * 0.2; y += row) { // White rows: wide in the upper third, where the light falls, thin below.
      const light = 0.62 * (1 - min(1, abs((y - top) / (size * 0.74) - 0.34) * 1.5)) + 0.14;
      g.beginPath();
      for (const side of [-1, 1]) for (let i = 0; i <= W / 6; i++) {
        const at = side < 0 ? i * 6 : W - i * 6;
        g.lineTo(at, y + size * 0.02 * sin((at / size) * 6 + y * 0.05) + (side * row * light) / 2);
      }
      g.fill();
    }
  });
}

/** A dry seal in the second ink, with the arch of the hall. */
function seal(g: Ctx, x: number, y: number, r: number, [, paper, second]: Look) {
  g.fillStyle = second;
  g.beginPath();
  for (let i = 0; i <= 144; i++) { const a = (i / 144) * 2 * PI, q = r * (i % 6 < 3 ? 1 : 0.93); g.lineTo(x + q * cos(a), y + q * sin(a)); }
  g.fill();
  g.strokeStyle = paper;
  for (const [q, wide] of [[0.84, 2.5], [0.77, 1.3]]) { g.lineWidth = wide; g.beginPath(); g.arc(x, y, r * q, 0, 7); g.stroke(); }
  g.lineWidth = r * 0.07;
  for (const q of [0.5, 0.32, 0.14]) { g.beginPath(); g.moveTo(x - r * q, y + r * 0.42); g.lineTo(x - r * q, y - r * 0.02); g.arc(x, y - r * 0.02, r * q, PI, 0); g.lineTo(x + r * q, y + r * 0.42); g.stroke(); }
}

/** The draft, flat. `sum` comes with its commas. */
export function drawDraft(country: Country, sum: string, money: string): HTMLCanvasElement {
  const look = LOOKS[country] ?? PLAIN, [ink, paper, second] = look, sheet = canvas(W, H), g = sheet.getContext("2d")!;
  g.fillStyle = paper;
  g.fillRect(0, 0, W, H);
  // The ground: two families of waves that cross at a small angle, and a rosette on each side.
  g.save();
  g.beginPath(); g.rect(LEFT + 46, 62, W - LEFT - 108, H - 124); g.clip();
  g.strokeStyle = second;
  g.lineWidth = 1.5;
  g.globalAlpha = 0.5;
  for (let y = 30; y < H; y += 10) curve(g, 160, (t) => [t * W, y + 13 * sin(t * 15 + y / 60) + 5 * sin(t * 37 - y / 37)]);
  g.globalAlpha = 0.34;
  for (let y = 30; y < H; y += 14) curve(g, 160, (t) => [t * W, y + (t - 0.5) * 60 + 15 * sin(t * 13 - y / 50)]);
  g.globalAlpha = 0.62;
  g.lineWidth = 1.7;
  for (const x of [MID - 472, MID + 472]) rosette(g, x, 270, 172, 16);
  g.restore();
  border(g, look);

  const path = (d: string, x: number, y: number, size: number, color: string) => {
    const p = new Path2D(d);
    g.save();
    g.translate(x, y);
    g.scale(size, size);
    Object.assign(g, { fillStyle: color, strokeStyle: paper, lineJoin: "round", lineWidth: 20 });
    g.stroke(p);
    g.fill(p);
    g.restore();
  };
  path(HOUSE, MID - HOUSE_WIDTH * 0.105, 118, 0.21, second);
  path(TITLE, MID - TITLE_WIDTH * 0.205, 196, 0.41, ink);

  // "Pay 3,950,000" and under it "naira", as large as there's room.
  g.font = "400 100px Gloock";
  const pay = g.measureText("Pay").width * 0.86, wide = g.measureText(sum).width / 100, gap = 38;
  const size = min(190, (1050 - pay - gap) / wide), start = MID - (pay + gap + wide * size) / 2, base = 312 + size * 0.24;
  const say = (words: string, x: number, y: number, px: number) => {
    Object.assign(g, { font: `400 ${px}px Gloock`, fillStyle: ink, strokeStyle: paper, lineWidth: 14, lineJoin: "round", textAlign: "center" });
    g.strokeText(words, x, y);
    g.fillText(words, x, y);
    return g.measureText(words).width;
  };
  engrave(g, sum, start + pay + gap + (wide * size) / 2 - 5, base, size, look);
  say("Pay", start + pay / 2, base, 86);
  const half = say(money, MID, 450, 92) / 2 + 34;
  g.lineWidth = 3;
  g.strokeStyle = ink;
  for (const way of [-1, 1]) for (const [y, short] of [[418, 0], [430, 26]]) { g.beginPath(); g.moveTo(MID + way * (half + short), y); g.lineTo(MID + way * (350 - short), y); g.stroke(); }
  seal(g, 1180, 420, 58, look);

  // Paper isn't one flat colour: a little cloud in it.
  let seed = 11;
  const chance = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 70; i++) {
    const x = chance() * W, y = chance() * H, r = 40 + chance() * 130, stain = g.createRadialGradient(x, y, 0, x, y, r);
    stain.addColorStop(0, i % 2 ? "rgba(112,74,24,.05)" : "rgba(255,250,235,.07)");
    stain.addColorStop(1, "rgba(112,74,24,0)");
    g.fillStyle = stain;
    g.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  return sheet;
}

/** The part of the hall's picture that a lying draft fills, its shadow included: left, top, width and height. */
export const DRAFT_AT = [1448, 732, 336, 130] as const;
/** Where its corners would be if it lay flat, clockwise from the top left. */
const CORNERS = [[1465, 751], [1707, 756], [1762, 847], [1486, 829]] as const;

/** From a place on the sheet to a place in the picture. */
const onStone = (() => {
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = CORNERS;
  const dx1 = x1 - x2, dx2 = x3 - x2, sx = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, sy = y0 - y1 + y2 - y3, all = dx1 * dy2 - dx2 * dy1;
  const g = (sx * dy2 - dx2 * sy) / all, h = (dx1 * sy - sx * dy1) / all;
  return (u: number, v: number): [number, number] => {
    const w = g * u + h * v + 1;
    return [((x1 - x0 + g * x1) * u + (x3 - x0 + h * x3) * v + x0) / w, ((y1 - y0 + g * y1) * u + (y3 - y0 + h * y3) * v + y0) / w];
  };
})();

/** How high the sheet stands over the stone: it was folded in three, and its corners have come up. */
function height(u: number, v: number): number {
  const fold = (at: number, wide: number) => max(0, 1 - abs(u - at) / wide) ** 1.25;
  const corner = (x: number, y: number, reach: number) => max(0, 1 - hypot(u - x, (v - y) * 0.6) / reach) ** 2;
  return 0.6 + 7.2 * fold(0.345 + 0.012 * v, 0.27) + 4.6 * fold(0.67 - 0.01 * v, 0.24) * (0.75 + 0.35 * v) + 6.5 * corner(0, 0, 0.3) + 7.5 * corner(1, 0, 0.36) + 4 * corner(1, 1, 0.22) + 3 * corner(0, 1, 0.2);
}

/** Lays the draft on the stone: bent, lit and with its shadow, for the shade or for the sun. `dots` is how many real pixels one of the
 *  picture's has on this screen. */
export function layDraft(to: HTMLCanvasElement, flat: HTMLCanvasElement, sun: boolean, dots: number) {
  const [left, top, width, high] = DRAFT_AT, k = min(6, max(2, dots * 2)), w = round(width * k), h = round(high * k);
  // Not sharper than the screen can show, or its lines would flicker into stripes.
  const small = min(1, (290 * k) / W), art = canvas(W * small, H * small), a = art.getContext("2d", { willReadFrequently: true })!;
  a.imageSmoothingQuality = "high";
  a.drawImage(flat, 0, 0, art.width, art.height);
  const from = a.getImageData(0, 0, art.width, art.height).data;

  const big = canvas(w, h), g = big.getContext("2d")!, out = g.createImageData(w, h), px = out.data;
  const COLS = 72, ROWS = 54;
  const points = Array.from({ length: (COLS + 1) * (ROWS + 1) }, (_, i) => {
    const s = (i % (COLS + 1)) / COLS, v = ((i / (COLS + 1)) | 0) / ROWS, u = mix(cutAt(v), 1, s), z = height(u, v), e = 0.004;
    const [x, y] = onStone(u, v);
    const along = (height(u + e, v) - height(u - e, v)) / (2 * e) / 245, down = (height(u, v + e) - height(u, v - e)) / (2 * e) / 190;
    const light = sun ? 0.97 + along * 1.15 - down * 0.5 : 0.9 + along * 0.95 + down * 0.35 - 0.1 * between(0.2, 1, v);
    return { s, u, v, z, x: (x - left) * k, y: (y - z - top) * k, light: max(0.45, min(1.12, light)) };
  });
  type P = (typeof points)[number];
  // The colour of white paper there, taken from the rendered notes.
  const [red, green, blue] = sun ? [0.87, 0.775, 0.645] : [0.55, 0.445, 0.33];
  const triangle = (a: P, b: P, c: P) => {
    const all = (b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y);
    if (!all) return;
    for (let y = max(0, Math.ceil(min(a.y, b.y, c.y))); y <= min(h - 1, max(a.y, b.y, c.y)); y++) {
      for (let x = max(0, Math.ceil(min(a.x, b.x, c.x))); x <= min(w - 1, max(a.x, b.x, c.x)); x++) {
        const q = ((x - a.x) * (c.y - a.y) - (c.x - a.x) * (y - a.y)) / all, r = ((b.x - a.x) * (y - a.y) - (x - a.x) * (b.y - a.y)) / all;
        if (q < -1e-4 || r < -1e-4 || q + r > 1.0001) continue;
        const u = a.u + (b.u - a.u) * q + (c.u - a.u) * r, v = a.v + (b.v - a.v) * q + (c.v - a.v) * r;
        const light = a.light + (b.light - a.light) * q + (c.light - a.light) * r;
        const sx = min(art.width - 1.001, max(0, u * art.width - 0.5)), sy = min(art.height - 1.001, max(0, v * art.height - 0.5));
        const ix = sx | 0, iy = sy | 0, fx = sx - ix, fy = sy - iy, at = (iy * art.width + ix) * 4, below = at + art.width * 4, o = (y * w + x) * 4;
        for (let i = 0; i < 3; i++) {
          const tone = (from[at + i] * (1 - fx) + from[at + 4 + i] * fx) * (1 - fy) + (from[below + i] * (1 - fx) + from[below + 4 + i] * fx) * fy;
          px[o + i] = tone * light * (i === 0 ? red : i === 1 ? green : blue);
        }
        px[o + 3] = 255;
      }
    }
  };
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const i = r * (COLS + 1) + c, [p, q, s, t] = [points[i], points[i + 1], points[i + COLS + 2], points[i + COLS + 1]];
    triangle(p, q, s);
    triangle(p, s, t);
  }
  const outline = [...points.filter((p) => p.v === 0), ...points.filter((p) => p.s === 1), ...points.filter((p) => p.v === 1).reverse(), ...points.filter((p) => p.s === 0).reverse()];
  g.putImageData(out, 0, 0);

  to.width = round(width * dots);
  to.height = round(high * dots);
  const o = to.getContext("2d")!;
  o.scale(dots / k, dots / k);
  o.imageSmoothingQuality = "high";
  /** The sheet's shadow falls towards us, the longer the higher it stands. */
  const shadow = (long: number, aside: number, soft: number, alpha: number) => {
    o.save(); // Drawn out of sight, so that only its soft shadow is seen: `filter` isn't in every Safari.
    Object.assign(o, { fillStyle: "#000", shadowColor: `rgba(2,5,2,${alpha})`, shadowBlur: soft * 2 * dots, shadowOffsetX: 4 * to.width });
    o.beginPath();
    for (const p of outline) o.lineTo(p.x + p.z * aside * k - (4 * to.width * k) / dots, p.y + p.z * (1 + long) * k);
    o.fill();
    o.restore();
  };
  if (sun) shadow(1.05, 0.55, 0.7, 0.86), shadow(0.2, 0.1, 1.1, 0.5);
  else shadow(0.25, 0.1, 2.6, 0.62), shadow(0, 0, 0.9, 0.7);
  o.drawImage(big, 0, 0);
  // The edge towards us catches a little light: the paper has a thickness.
  o.lineWidth = 0.55 * k;
  o.strokeStyle = sun ? "rgba(255,240,208,.75)" : "rgba(214,176,128,.42)";
  o.beginPath();
  for (const p of points.filter((p) => p.v === 1)) o.lineTo(p.x, p.y);
  o.stroke();
}
