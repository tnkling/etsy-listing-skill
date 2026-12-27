# Buyer inputs and personalization

Design the smallest order form that lets the seller fulfill the order correctly. Verify changing controls in the actual shop or [Etsy Custom options guide](https://help.etsy.com/hc/en-us/articles/360000344528-How-to-Offer-Personalized-Listings) and [variations guide](https://help.etsy.com/hc/en-us/articles/115015664047-How-to-Add-Variations-to-Your-Listings). Check category, listing type and editor availability. If a feature is missing, flag it and give an honest alternative.

## Decide what belongs where

| Decision | Etsy control | Setup |
| --- | --- | --- |
| One fixed product, all files included, or a template buyers edit themselves | No extra input | Explain what arrives and who edits it. Avoid requesting information the seller never uses. |
| Physical choices affecting price, stock, SKU or fulfillment, such as garment size | Variation dropdown | Up to three attributes where supported. Prefer standard attributes. Keep size and color separate. Map known prices, SKUs, photos and unavailable combinations. Do not invent inventory. |
| Fixed choices that customize the same item, such as lettering style | Custom options → List of options | Offer only supported choices. Use short, distinct labels in the same order as the photo guide. Up to 30 per list. Skip a one-option dropdown. |
| Unique buyer wording, initials, date or number | Custom options → Text box | Give the exact placement, spelling or format, real design limit and one fictitious example. Set a limit between 1 and 1,024 characters that the product can accommodate. |
| Customer photo, artwork or logo | Custom options → File upload | One upload field per listing. Set file count, purpose, quality guidance and labels where needed. Up to ten files of up to 100 MB each. Etsy lists JPG, PNG, SVG, HEIC and PDF. Recommend only formats the seller can process. |
| One-off design that needs a quote or agreement first | Custom request | Identify what must be agreed before purchase. Do not promise checkout can resolve a bespoke scope. |

Use at most five Custom options fields total, separate from variations. Each field should answer one question. Digital listings currently lack variation dropdowns. For seller-personalized digital work, confirm a made-to-order workflow and available Custom options. If a digital product needs differently priced versions, consider separate listings. Never imply instant delivery when the seller must finish the design.

Required means the seller cannot fulfill without the answer. For optional input, explain what happens if blank when known. Avoid requiring “N/A.” If a default is unknown, ask the seller or flag it privately. Etsy supports add-on pricing on optional text boxes via Etsy.com. Only use a confirmed amount and currency. Avoid double charging through both a variation and a text field. Never assume the editor can hide, require or price a field based on another selection. For incompatible branches, simplify the offer or suggest separate listings.

## Write the setup

Return one row per control in checkout order. Include the Etsy control, exact title, required status, options or text limit, and paste-ready instructions where supported. Label private setup notes separately. Include a short “How to order” paragraph if the listing needs one. Do not put production notes in the buyer's prompt.

- Ask for text exactly as it will appear. Specify capitalization, line breaks, spacing, symbols and date format only when they matter. For a monogram, distinguish display order from name order. For a date, spell the month or use an unambiguous format. Test the longest supported input in the actual design, especially wide letters and accented characters. If capacity is unknown, give a proposed limit to test in seller notes and omit unverified numbers from public copy.
- For multiple personalized items, show how to associate each entry with the correct item. If each unit is different, recommend adding each configured item separately where supported. Check how quantity works. Never assume one input repeats or that checkout provides a field per unit.
- On required uploads, every label requires a file. Do not combine a required image and an optional extra as two required labels. Avoid requesting private details unrelated to production. Keep proofing, timing, returns and revisions out of promises unless confirmed.
- For personalized commercial products, the first image should show a finished personalized example. Use an additional photo to display options. Check that the names on the chart, dropdown and description match.

## Worked example

Suppose a stocked luggage tag comes in navy and tan, with a required name up to 12 characters and two included fonts. Both colors use the same lettering options.

| Control | Buyer sees | Setup |
| --- | --- | --- |
| Variation | Tag color | Navy, Tan. Track inventory by color. |
| List of options | Lettering style | Required. Block, Script. Use these labels on the sample photo. |
| Text box | Name on front | Required, 12 characters. “Enter one name exactly as it should appear on the front. Up to 12 characters including spaces. Example: Mia Rose.” |

Buyer copy — “Choose a tag color and lettering style, then type the name for the front. Check the spelling before adding the tag to your cart.”

If an optional back engraving is also confirmed, a suitable prompt is “Enter the message for the back. Leave blank for a plain back.” Only add a fee or length if confirmed. For a different item requiring a portrait, a possible prompt is “Upload one clear, well-lit photo showing your pet’s entire face. Avoid filters and cropped ears.”

## Verify an order

Walk through a normal example and one failure case, such as missing required text, an unavailable combination, a blank optional field or two different names. Confirm the seller can tell exactly what to make and charge. Label this as a simulated review unless the live editor was tested.

The checker accepts configuration only, never buyer records. Count variations separately. Use the exact type names below, a boolean for required, and omit unknown or irrelevant settings. An optional `addon` boolean indicates whether a text field charges extra. Limits, prices, file formats and actual combinations still need the seller's confirmation.

```json
{"order_form":{"digital":false,"variations":["Tag color"],"fields":[
  {"type":"list","label":"Lettering style","required":true,"options":["Block","Script"]},
  {"type":"text","label":"Name on front","required":true,"limit":12,"example":"Mia Rose"}
]}}
```

For an offer with custom work, include `fulfillment` inside `order_form` using `instant_download`, `digital_made_to_order`, `physical_made_to_order` or `physical_stock`. Use `currency` for the shop currency. Include the final `instructions` on text or upload fields. The checker applies the publisher's limits of 45 characters per field title, 120 per prompt and 20 per dropdown option. Put dropdown instructions in the description. For a known optional text fee, use `"add_on_price":"4.50"` in shop currency. The older `addon` boolean is for checking a proposal only.

For an upload field use `{"type":"upload","label":"Pet photo","required":true,"files":1}`. The optional `labels` array identifies distinct uploads. If Python is unavailable, review these constraints manually.
