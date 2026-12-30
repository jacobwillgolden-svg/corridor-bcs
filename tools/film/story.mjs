/** A whole transfer, from the first paint to "sent", as a server would tell it to the page. The messages are those of the page's own tests. */
export async function story({ go, until, says, voice, press, shot, phone, messages, page }, film) {
  const ends = messages.flatMap((message, at) => (message.type === "state" && message.state === "listening" ? [at + 1] : []));
  const part = (n) => messages.slice(n ? ends[n - 1] : 0, ends[n]);
  const upTo = (list, type) => { const at = list.findIndex((one) => one.type === type); return [list.slice(0, at), list.slice(at)]; };
  const speak = async (list, ms, name) => {
    const [before, after] = upTo(list, "turn");
    await says(before);
    if (name) await shot(name);
    await go(ms);
    await says(after);
  };

  await go(film ? 1100 : 400);
  await shot("01-arriving-0.4s");
  await until(() => document.querySelector(".hall .first.here") && (document.documentElement.dataset.up === ""));
  await go(film ? 1500 : 2200, { move: [0.7, 0.45] });
  await shot("02-arrived");
  await go(500, { move: [0.13, 0.66] });
  await press(".start-row .primary");
  await go(250);
  await until(() => window.desk.line?.readyState === 1 && !!window.desk.line.onmessage);
  await says([{ type: "ready", seconds: 300, quote_seconds: 90, mode: "live", mic: true, closed: "", opens: "" }]);
  await go(250);
  await shot("03-lifting-0.5s");
  await until(() => document.querySelector(".hall.answered .gate-names"));
  await go(450, { move: [0.55, 0.5] });
  await shot("04-lifting-1s");
  await speak(part(0), film ? 700 : 1600);
  await go(300);
  await shot("05-whos-calling");

  const [you1, know] = [part(1).slice(0, 2), part(1).slice(2)];
  await says(you1);
  await go(film ? 350 : 700);
  await says(know.slice(0, 2));
  await go(300);
  await shot("06-known-0.3s");
  await speak(know.slice(2), film ? 700 : 1300);
  await shot("07-known");

  const ask = part(2), priced = ask.findIndex((one) => one.type === "tool");
  await says(ask.slice(0, priced));
  await go(film ? 400 : 700);
  await says(ask.slice(priced, priced + 1));
  await until(() => document.querySelectorAll(".piece.here").length > 5);
  await go(400);
  await shot("08-amount-0.4s");
  await go(film ? 500 : 900, { move: [0.62, 0.6] });
  await shot("09-amount");
  await says(ask.slice(priced + 1, priced + 4));
  await go(300);
  await shot("10-price-holds-0.3s");
  await go(film ? 500 : 900);
  await shot("11-price-holds");
  await speak(ask.slice(priced + 4), film ? 1700 : 2400);
  await shot("12-read-back");
  await says([{ type: "read_out", heard: true }]);
  await go(300);
  await shot("13-heard-0.3s");
  await go(film ? 500 : 900);
  await shot("14-heard");

  const yes = part(3), sent = yes.findIndex((one) => one.type === "tool");
  await says(yes.slice(0, sent));
  await go(film ? 650 : 900, { move: [0.7, 0.5] });
  await shot("15-yes");
  await says(yes.slice(sent, sent + 2));
  for (const [i, ms] of [200, 300, 400, 400, 500, 600].entries()) {
    await go(ms);
    await shot(`16-way-${i + 1}`);
  }
  await speak(yes.slice(sent + 2), 1500);
  await shot("17-sent");
  await go(film ? 1200 : 5000);
  await shot("18-sent-rest");
  if (film) return;
  await press(".end");
  await go(300);
  await shot("19-hanging-up-0.3s");
  await go(1500);
  await shot("20-hung-up");
}
