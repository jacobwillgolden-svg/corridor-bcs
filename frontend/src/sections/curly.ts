/** Texts that come from the server or a file have typewriter apostrophes. The page sets them as a printer does. */
export const curly = (text: string) => text.replaceAll("'", "’");
