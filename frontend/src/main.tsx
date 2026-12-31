import { createRoot, hydrateRoot } from "react-dom/client";
import { Page } from "./Page";
import { starts } from "./ui/room";
import { marksUnseen } from "./ui/unseen";
import "./App.css";
import "./hall/hall.css";
import "./call/call.css";
import "./call/his-voice.css";
import "./note/receipt.css";
import "./ui/hand.css";
import "./broken.css";

/** Takes over the first screen, which the build has written into the page already. */
export function start() {
  const root = document.getElementById("root")!;
  starts();
  if (root.firstElementChild) hydrateRoot(root, <Page />);
  else createRoot(root).render(<Page />); // npm run dev
  marksUnseen();
}
