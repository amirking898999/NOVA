# Manual QA checklist

Run `test.bat` first. Then check each item below in a real browser. Record the browser, device and result.

## Desktop (Chrome, Firefox, Edge, Safari if available)
- [ ] Home loads; headline and buttons are readable before the 3D sculpture appears.
- [ ] Sculpture appears within a few seconds and follows the pointer gently. Text and buttons stay clickable.
- [ ] Scrolling rotates and shrinks the sculpture; it stops rendering once the hero is off-screen (check CPU/GPU usage).
- [ ] Header hides when scrolling down and returns when scrolling up.
- [ ] "Start a Project" scrolls to the form; "Explore Our Work" scrolls to the work section.
- [ ] Each "Discuss this service" link preselects its project type and moves focus to the name field.
- [ ] Project filters show the right items; "All" restores them; the count is announced by a screen reader.
- [ ] Project detail page opens; concept label is visible; back link works.
- [ ] FAQ items open and close.
- [ ] Footer links, social links (new tab) and privacy page work.

## Mobile (iOS Safari, Android Chrome, or devtools at 360 px wide)
- [ ] No horizontal scrolling on any page.
- [ ] Menu button opens a full-screen menu; links close it; Escape or the button closes it; body does not scroll behind it.
- [ ] Menu still works after scrolling down (header is solid at that point).
- [ ] Sculpture sits behind the headline without hurting legibility. Touch-dragging scrolls the page normally.
- [ ] Tap targets are at least 44 px; form fields do not zoom the page on focus.
- [ ] Work grid collapses to one column; form fields stack.

## Keyboard and assistive technology
- [ ] Tab order is logical from the skip link onward; "Skip to content" works.
- [ ] Focus ring is visible on every link, button, field, chip and the menu toggle.
- [ ] Menu traps focus while open and returns it to the toggle on close.
- [ ] Form errors are announced, focus moves to the first invalid field, and each error is linked to its field.
- [ ] With a screen reader (NVDA or VoiceOver): landmarks, headings and the status messages read sensibly.
- [ ] 200 percent zoom and 400 percent reflow: nothing is cut off.

## 3D fallback and motion
- [ ] Disable WebGL (Chrome `chrome://flags`, or Firefox `webgl.disabled`): the CSS sculpture remains and nothing errors in the console.
- [ ] Turn on "reduce motion" in the OS: headline animation, scroll cue and filter animation stop; the sculpture renders as a still frame.
- [ ] Turn on Data Saver or throttle to Slow 3G: the page is usable before the 3D module arrives.
- [ ] Disable JavaScript: all content and the contact form still work; filters and menu degrade to plain lists and links.

## Contact form
- [ ] Empty submit shows an error for every required field.
- [ ] Invalid email and a short message show clear messages.
- [ ] Valid submit shows a sending state, then the thank-you page; the lead appears in the admin panel.
- [ ] Submitting twice quickly does not create duplicates (button is disabled while sending).
- [ ] With the server stopped, the form shows a connection error and keeps what you typed.

## Admin
- [ ] Sign in, sign out, and redirect to the login page when signed out.
- [ ] Create, edit, publish, unpublish and delete each of: service, project, FAQ item, testimonial. Public site updates.
- [ ] Upload a JPG, PNG and WebP cover; try a PDF and a renamed text file (both must be rejected).
- [ ] Change settings (headline, accent colour, contact email); the public site reflects them.
- [ ] Lead status changes, search, and CSV export (open in Excel and check no formula executes).
- [ ] Admin works at 360 px width.

## Performance and SEO (measure, do not assume)
- [ ] Run Lighthouse (mobile) on `/` and record Performance, Accessibility, Best Practices and SEO.
- [ ] Check LCP and CLS in the report; the hero text should be the LCP element.
- [ ] View source: title, description, canonical, Open Graph tags. Open `/sitemap.xml` and `/robots.txt`.
- [ ] Validate structured data (Google Rich Results Test) after setting real business details.
