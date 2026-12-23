---
title: Privacy and compliance - what the owner must hear about early
tags: [privacy, personal data, cookies, analytics, consent, accessibility, wcag, licence, fonts, commercial terms]
last_checked: 2026-12-22
sources: [https://europa.eu/youreurope/business/dealing-with-customers/data-protection/data-protection-gdpr/index_en.htm, https://europa.eu/youreurope/business/dealing-with-customers/data-protection/online-privacy/index_en.htm, https://commission.europa.eu/law/law-topic/data-protection/rules-business-and-organisations/principles-gdpr_en, https://www.gov.uk/service-manual/technology/working-with-cookies-and-similar-technologies, https://www.gov.uk/government/publications/data-use-and-access-act-2025-factsheets/data-use-and-access-act-factsheet-pec-regulations, https://www.gov.uk/service-manual/helping-people-to-use-your-service/understanding-wcag, https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/, https://www.w3.org/WAI/policies/european-union/, https://openfontlicense.org/ofl-faq/, https://creativecommons.org/share-your-work/cclicenses/]
licence: Our own words. The cookie and accessibility prompts are adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); the other sources are read for facts, on the date above.
---
# Privacy and compliance

These are prompts for the owner, not legal advice. Rules depend on the country, the business and the
people served. Your part is to raise the point early, in plain words, with what the plan does about
it; the owner decides, with a qualified adviser when it matters. Never tell an owner that they are
"compliant".

## Personal data

Personal data is anything about a person who can be identified: a name, an email address, a photo, a
shift, an address with an order. Ask when the plan stores or sends any:

- What do you need it for? If nobody can say, do not collect it.
- **Where it lives:** which service and which region, and who else can open it (the host, an email
  provider, an analytics tool).
- How long is it kept, and what removes it?
- How does someone see, correct or delete theirs, and who does that work?
- Is any of it sensitive (health, beliefs, children, money)? If so, say plainly that this raises the
  care the project needs, and suggest that the owner takes advice before collecting it.

Say: "This stores your staff's first names and working hours on a server in Frankfurt. You would be
responsible for it. Do you want that, or should it stay on your laptop?"

The least you can keep is the easiest to protect. Offering "we do not store it" is often the best option
on the sheet.

## Cookies, analytics and consent

- In the EU, cookies and similar storage that the service cannot work without (keeping someone signed
  in, a shopping basket) usually need no consent; analytics and advertising ones usually do, before they
  are set, and withdrawing consent must be as easy as giving it.
- The UK's rules are similar but, since the Data (Use and Access) Act 2025, allow some storage used only
  for statistics about the site itself without consent, if visitors are told and can object. Many
  analytics tools do more than that. Check the current guidance before relying on it.
- The simplest site has none, and then needs no banner. Recommend that unless the owner names a decision
  the numbers would change.
- Ask: "Do you want visitor statistics? If yes, who will read them, and how often?" Offer nothing, the
  host's own counts, or an analytics tool with what it stores and its price.
- Embedded maps, videos, fonts and social buttons loaded from another company can send visitors' data to
  it. Prefer a link, or a copy the project serves itself.

## Accessibility

- Vesper's baseline is WCAG 2.2 AA, for every project. It is not an option on the sheet, and it is not
  removed to save time.
- Some owners also have a legal duty: public bodies in many countries, and businesses selling some
  products and services in the EU under the European Accessibility Act. Ask who the site is for and where;
  the owner checks what applies.
- Tell the owner what they must supply: text for images that carry meaning, captions for video,
  and words that a hurried reader understands.
- An automated scan passing does not prove it is accessible. Say what was checked and what was not.

## Commercial terms of free tiers

- A free plan may forbid commercial use, sleep when idle, expire, or have no backups. A shop, a client's
  site and a page with adverts all count as commercial for some hosts.
- Ask: "Will this make money, now or later, for you or a client?" Then read the tech lead's `hosting.md`
  and its dated limits before you show options.
- Say what happens at the limit: it stops, it slows, or it bills.

## Licences of content and fonts

- **Text, photos, logos:** ask who made each and whether the owner may use it here. "I found it online"
  is not permission. Placeholders are labelled as placeholders and listed in "Open questions".
- **Creative Commons:** most of its licences ask for credit; NC excludes commercial use, ND excludes
  changed versions, SA asks for the same licence on changes. CC0 asks for nothing.
- **Fonts:** the SIL Open Font License lets a project bundle and serve a font, with its copyright and
  licence text kept, and forbids selling the font on its own. A commercial font needs a web licence, and
  a font on the owner's laptop is not proof of one.
- **Packages:** the tech lead's library rubric checks code licences. You only make sure that the owner
  hears about one that restricts what they can do.

## Where it goes in the plan

- Data kept, where and for how long: "Content" in `plan/product.md`, and the data model with the tech lead.
- Hosting, auth, analytics and region: owner decisions, on the recommended set.
- Anything the plan leaves undone (no deletion screen, no backup): a proposed risk in plain words
  (`risks-and-assumptions.md`).
