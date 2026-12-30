import btc from "./art/btc-small.webp?no-inline";
import eth from "./art/eth-small.webp?no-inline";
import usd from "./art/usd-small.webp?no-inline";
import usdc from "./art/usdc-small.webp?no-inline";
import usdt from "./art/usdt-small.webp?no-inline";

/** Made by tools/coins. Addresses only (no-inline): nothing here is fetched before a coin is on the page. */
export const ART: Partial<Record<string, string>> = { USD: usd, USDT: usdt, USDC: usdc, BTC: btc, ETH: eth };
