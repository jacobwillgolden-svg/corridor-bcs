/** A switch for each of the newest pieces. One that fails can go out by itself: set it to false. */
export const PIECES = {
  /** The banker's draft for a country without a note (hall/Draft.tsx). Without it that place stays empty. */
  draft: true,
  /** The made-up customer's card on the counter (hall/IdCard.tsx). Without it the slip shows the two numbers all the same. */
  card: true,
  /** The brass cash register in a transfer to another country (hall/Register.tsx). Without it the dollars lie on the counter. */
  register: true,
  /** The globe beside the tube (hall/Globe.tsx). */
  globe: true,
  /** The noises of the cash register, only while the microphone is closed (hall/Noises.tsx). */
  sounds: true,
};
