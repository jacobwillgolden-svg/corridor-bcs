/** Marks the hall while nobody sees it, so that its clocks and lights wait (hand.css). The hall is in the page from the first moment, and stays the
 *  same element for as long as the page is open. */
export function marksUnseen() {
  const hall = document.querySelector(".hero");
  if (hall) new IntersectionObserver(([entry]) => hall.toggleAttribute("data-unseen", !entry.isIntersecting)).observe(hall);
}
