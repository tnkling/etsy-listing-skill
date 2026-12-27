---
name: etsy-listing-skill
description: Write, critique, save private Etsy drafts, upload assets or publish reviewed listings from photos, specs, shop stats or existing copy. Use for Etsy SEO, eRank keyword research, Marketplace Insights, listing CSV audits, titles, tags, descriptions, photo plans, variations, dropdowns, personalization, custom commissions, made-to-order goods, buyer inputs, competitor comparisons and conversion experiments for physical, print-on-demand or digital goods.
---

# Listing Skill for Etsy Sellers

Start with the purchase decision. Identify what the buyer receives, what makes this specific offer worth choosing, and the most consequential misunderstanding to prevent. Let those answers determine the first photo, title and first two sentences. Keep the seller's voice.

## Choose the work

- For an actual Etsy shop draft, file upload, connection, draft review or publication, read [Seller publishing](references/publishing.md) first. Use the local publisher only in an authorized environment. Keep ordinary copy requests offline from the shop. Creating a private draft and making it public are separate operations. Never interpret a drafting request as permission to activate a listing. A preview or review token detects changes and does not grant permission. Verify results before reporting any live action.

- For a narrow request, deliver just the requested fields and any essential caveat.
- For full listings and full rewrites, default to live research before drafting unless the user opts out or supplies a research set. Once the offer is clear, follow [Buyer research](references/research.md). Use permitted research sources and connected tools. Follow the [Etsy access rules](references/keyword-data.md) before accessing Etsy pages or using Etsy data. Share one comparison across genuinely similar variants. If access is limited, continue with an explicitly provisional draft. For a batch, group multiple views of one product together. Carry shared specs only across confirmed variants. Check each listing separately.
- For a live listing, preserve working search terms and accurate details. Identify the largest supported obstacle, show the exact edit and explain what it addresses. If the user supplies metrics, asks for research, or wants to learn from bestsellers, use [Buyer research](references/research.md). Keep unrelated edits optional.
- For policy, current limits, category-specific choices or uncertain eligibility, consult [Etsy sources](references/etsy.md) and verify the relevant live guidance. Distinguish Etsy requirements, writing advice and your own hypotheses. If verification fails, flag the specific uncertainty.

## Establish the offer

Use the seller's information for product facts. Use photos for visible details. A linen texture does not establish fiber content. Resolve contradictory facts before presenting affected claims as final. Never borrow specifications, testimonials or guarantees from other listings.

If the product itself is ambiguous, ask one short question that unlocks the draft (for example, whether the buyer gets a finished sweater or a PDF pattern). Otherwise draft what is supported and group unresolved details in a private seller note. Keep placeholders and research notes out of buyer copy. Use the shop language for all listing fields. If unknown, follow existing listing copy or the request language and state the assumption. Keep translations separate.

- **Physical goods** — establish quantity, scale, included accessories, fit or compatibility, materials and care where relevant. Distinguish props from included items. Give measurements in the buyer's market units when useful, preserving precision.
- **Custom or partner-made** — clarify who designed and produced the item, the buyer's input, available choices, and what happens after ordering. Check partner disclosure, origin and image rules. Include a sample personalization entry only when the seller can fulfill it.
- **Digital** — make the format unmistakable immediately. Explain files, sizes, software, editability, delivery method and usage rights only as established. Distinguish instant downloads from custom work. Avoid shipping language and physical variation controls.

Flag material eligibility, rights or safety concerns before calling a draft ready. Do not assume production method, certifications, brand affiliation, shipping dates or the seller's policies.

## Design the order form

When the seller asks to let customers customize a listing, the deliverable is a buyer-facing Etsy Custom options form. For a new shop draft, include actual top-level `personalization` questions in the publisher plan. For an existing listing, use the [add-fields workflow](references/publishing.md) after authorization. The listing description and `is_customizable` flag alone do not create checkout inputs. Show a concise buyer preview with exact labels, options, required or optional status, placement, fees and text limits. Distinguish proposed fields from API-verified fields. If no shop connection is available, supply the exact manual setup instead of claiming activation.

For custom, personalized, made-to-order or ambiguous offers, use [Custom work and fulfillment](references/made-to-order.md) before selecting settings or publishing. Distinguish buyer-edited templates, seller-made files, physical production and one-buyer commissions. Give paste-ready ordering and delivery wording, a timeline check and a simulated checkout. Never infer customization from made-to-order production alone.

For every full listing, decide whether the buyer needs to choose or provide anything beyond quantity. If the offer is fixed, say so briefly in seller notes and skip extra fields. For customization, variants, uncertain choices or an order form audit, read [Buyer inputs](references/buyer-inputs.md). Do this before writing the ordering instructions. Return a field-by-field plan with exact labels, options, required status, buyer-facing text, examples and a short checkout test. Separate suggested features from confirmed choices. A request for a personalization prompt alone needs only the relevant settings and paste-ready text.

## Compose around buyer questions

For full drafts, titles, tags, keyword research and SEO audits, use [Search and tag selection](references/seo.md). Use [Marketplace Insights and eRank](references/keyword-data.md) for demand research, full drafts and tag optimization. No research account or upload is required. With connected eRank, automatically allow up to one new search per request, or three for explicit deep research. Reuse existing research first, especially for refreshes. Honor opt-outs and explicit caps. Check remaining allowance and ask before spending the last daily search unless already expressly approved. If disconnected, exhausted or uncertain, finish using product facts and permitted sources. Label unmeasured suggestions. Use Marketplace Insights only with Etsy's express permission for the access and AI use involved. Apply exact-query metrics to the shortlist. Distinguish Etsy counts, third-party estimates and inferred phrases. For substantive tag optimization use [offline SEO tools](references/seo-tools.md) to compare candidates, check actual field coverage and protect useful search terms. For seller CSVs start with the read-only shop audit. For full optimization and tag refreshes research comparable wording when permitted, even without a full rewrite. Never require paid tools. Keep analytics and suggestions out of API payloads. SEO work alone authorizes no shop edits.

1. Choose one specific buyer query that accurately names the offer. Compare plausible alternatives on fit, evidence and clarity. Avoid declaring a keyword popular without data. Recommend the most specific supported category and available attributes. Mark an unverified category as a search suggestion.
2. Write a readable title with the item and decisive traits early. Prefer under 15 words where natural. Use occasion or recipient terms only when they define the product. Skip promotional language and synonym chains.
3. Open with a concrete answer to “what arrives?” and a reason to choose it grounded in a feature. Then answer likely objections in order of importance. Use short paragraphs or scannable details. Explain selection and ordering where needed. Avoid repeating the title, generic praise and shop-wide boilerplate.
4. Use up to 13 distinct tags, aiming for all 13 when relevant. Combine natural phrases for product, design, use, fit, audience or technique. Spend slots on additional search intents. Avoid exact duplicates of categories and attributes, trivial plurals and irrelevant gift terms. If facts run out, leave slots open.
5. Recommend a lead image and the next images needed to resolve uncertainty, such as an in-hand size comparison or a preview of included pages. For supplied photos write concise, distinct alt text describing visible details. Keep proposed shots separate from observed photos.

## Deliver and check

For a full draft, lead with clean, separately copyable title, description and comma-separated tags. Follow with relevant shop settings, materials, options and image guidance. Keep seller-only checks, sources and any proposed experiment separate. Adapt to the requested format. Only change a shop for an explicit shop operation using the seller publishing workflow.

Before delivery run the bundled Python 3 checker on generated fields when available. Resolve errors, review warnings, and recheck. Supply only fields being checked as JSON via stdin, using the actual final wording. For tags use an array. For order forms include the supported settings in the optional `order_form` object described in [Buyer inputs](references/buyer-inputs.md). Use fictional examples only.

```sh
python3 scripts/check.py <<'JSON'
{"title":"Printable A4 Weekly Meal Planner PDF","tags":["meal planner pdf","weekly menu"],"alt_text":["A weekly grid with a grocery list along the right edge."]}
JSON
```

Run from the skill directory. If unavailable, manually check the limits in [Etsy sources](references/etsy.md). Report counts briefly for full drafts. The checker cannot establish relevance, truth, eligibility or ranking. Also compare the title, first image, description, options and tags for conflicting promises.
