# Listing Skill for Etsy Sellers

Turn product photos, specifications or existing shop copy into Etsy listings. Research comparable items, write original titles and descriptions, choose search terms and tags, and design the buyer's order form.

**[Download for Claude](https://github.com/tnkling/etsy-listing-skill/releases/latest/download/etsy-listing-skill.zip)** · **[Download for Gemini Apps](https://github.com/tnkling/etsy-listing-skill/releases/latest/download/etsy-listing-skill-gemini.zip)** · [Install in a coding agent](#coding-agents)

## Improve tags and search visibility

Start with a product, an existing listing or a [listing CSV](https://help.etsy.com/hc/en-us/articles/360000343508-How-to-Download-Your-Listing-Information). Add your shop language, category and selected attributes if available. For stronger evidence, use connected eRank or authorized, dated search data. No account connection is required.

> Audit my current tags for this custom pet portrait. I deliver a digital file after approval. Keep the search terms that brought orders, show the weakest slots and give me a copyable replacement set.

The skill compares buyer intents, flags plural and reordered duplicates, checks category and attribute overlap and looks for misleading promises. For example, if “portrait from photo” brought orders, keep that phrase where it reads naturally. Drop “instant download” for a commission. A style attribute such as “watercolor” can still be part of a specific tag like “watercolor dog art.”

The [offline SEO tools](references/seo-tools.md) can shortlist up to 13 relevant phrases, compare a rewrite with the original and audit a CSV without editing the shop. The agent supplies product context and evidence. The tools do not estimate search volume or predict rankings.

## Keyword research with or without an account

> I sell made-to-order digital pet portraits in the US. Research buyer phrases and write an optimized listing. Explain the title choice and give me 13 relevant tags if they fit.

- **No research accounts** — start with a photo or product details. The skill can use permitted public sources for wording, or work offline. It suggests a title, description and tags based on the product and flags unmeasured demand. Optional [Google Trends](https://support.google.com/trends/answer/4365533?hl=en) comparisons show relative interest on Google only.
- **Connected eRank** — [Connect eRank](https://erank.com/ai-connector) in a supported assistant for live estimates. No search count needed. Routine work uses up to one new search per request, shared across variants. Refreshes reuse relevant research first. Ask for “deep research” for up to three searches. The assistant asks before using the last daily search unless you already approved it. If the allowance is unknown or exhausted, work continues without new searches.
- **Your controls** — say “skip eRank”, “work offline” or set a different search cap. A request for 13 tags or five comparable listings does not authorize that many searches.
- **[Etsy Marketplace Insights](https://help.etsy.com/hc/en-us/articles/35122361353239-How-Do-I-Use-Etsy-s-Marketplace-Insights-Tool)** — optional. The listing API cannot retrieve these figures. [Etsy's terms](https://www.etsy.com/legal/terms-of-use) require express permission for automated access and use of Etsy data in AI prompts. Signing in alone is insufficient. Without that permission, the skill uses connected eRank within your budget for general research. No screenshots required.

The skill compares Etsy's 30-day searches with each phrase's competition and keeps [eRank monthly estimates](https://help.erank.com/hc/bulk-keyword-tool/) separate. It prioritizes terms that brought your shop orders and visits. Only the exact phrase receives its data. A hidden search count stays unknown.

[Setup, examples and local CSV or JSON import](references/keyword-data.md)

## Save a draft or publish on Etsy

The term 'Etsy' is a trademark of Etsy, Inc. This Application uses Etsy's API, but is not endorsed or certified by Etsy.

**[Download the optional local publisher](https://github.com/tnkling/etsy-listing-skill/releases/latest/download/etsy-listing-publisher.zip)** · [Connect your shop and see an example plan](references/publishing.md)

| Action | Result |
| --- | --- |
| Write or preview | Draft the copy and inspect a local file plan. No shop changes. |
| Create a shop draft | Save a real private draft, upload listing images, buyer downloads and supported personalization fields. |
| Review and publish | Check a specific shop draft, confirm the public offer and fees, activate it and check its live status. |

For live operations use the Git checkout or extract the publisher ZIP into a trusted directory. You need a registered, authorized Etsy app for your shop, OAuth consent, Python 3.10+ and network access. The Claude and Gemini skill ZIPs contain the writing workflow, offline checker and instructions. They do not embed the network client or connect an account. Each seller supplies their own app credentials locally. Never paste keys into chat.

Try “Prepare my listing plan and preview the buyer files without changing my shop.” Then “Create this as a private Etsy draft only.” Once satisfied, request a review before authorizing publication. Publishing incurs [Etsy fees](https://help.etsy.com/hc/en-us/articles/360035902374-Etsy-Fee-Basics). Complete complex inventory variations and unsupported settings in Shop Manager.

## Let buyers customize a listing

Ask “Add a required name box (12 characters) and a Block or Script dropdown to my draft. Show me the form before saving.” The publisher sends actual Etsy Custom options and reads them back. It can also add a buyer photo upload or charge for optional text.

For an [existing listing](references/publishing.md#add-buyer-fields-to-an-existing-listing), preview the full form before appending questions. The client preserves existing fields and prices. A live change requires explicit authorization. You can also use the seller instructions to enter the same choices in Shop Manager.

## Custom and made-to-order listings

The skill distinguishes a buyer-editable download from a file the seller creates after purchase. It also handles physical production with or without personalization. For one-buyer commissions it checks whether a private custom order is appropriate.

- Get field labels, required and optional settings, copyable buyer prompts, example entries and a checkout walkthrough.
- Plan the proof and revision steps, processing window, production partner handoff and final delivery.
- Check a physical processing profile before creating a made-to-order draft. Keep instant files off a made-to-order digital listing.
- Configure optional paid text fields and check that Etsy returned the intended choices and fees.

[See worked examples for a digital portrait, engraved tag and handmade bowl](references/made-to-order.md).

## Example

> I sell luggage tags in navy and tan. I track stock by color. Buyers choose Block or Script lettering and enter a name up to 12 characters. What should I ask at checkout?

| Field | Control | Settings |
| --- | --- | --- |
| Tag color | Variation | Navy, Tan. Track stock by color. |
| Lettering style | Custom options → List of options | Required. Block, Script. |
| Name on front | Custom options → Text box | Required. Limit of 12 characters. |

**Buyer instructions**

> Enter one name exactly as it should appear on the front. Use up to 12 characters, including spaces. Example: Mia Rose.

The skill also suggests upload instructions, optional fields, photo guides and checks for incompatible choices. For fixed products it can recommend skipping extra inputs. Only offer choices you can fulfill.

## Installation

### Claude.ai and Cowork

1. Download [etsy-listing-skill.zip](https://github.com/tnkling/etsy-listing-skill/releases/latest/download/etsy-listing-skill.zip). Keep it zipped.
2. In [Claude Plugins](https://claude.ai/plugins), choose **Add → Upload plugin**. If your sidebar shows Customize, use **Customize → Skills → + → Create skill → Upload a skill**.
3. Select the ZIP and enable the skill. See [Claude’s guide](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

### Gemini Apps

Download [etsy-listing-skill-gemini.zip](https://github.com/tnkling/etsy-listing-skill/releases/latest/download/etsy-listing-skill-gemini.zip). On the Gemini Skills page, choose **Create → Upload**, select the ZIP and finish the upload. Availability depends on your account. See [Google’s import guide](https://support.google.com/gemini/answer/18977944?hl=en).

Both packages include the same instructions, references and offline checker. Claude gets a named folder inside the ZIP. Gemini gets `SKILL.md` at the archive root. Use the download links above to skip manual repacking. GitHub’s automatic source archives contain the whole development repository.

### Coding agents

For [Codex](https://developers.openai.com/codex/skills/), [Gemini CLI](https://geminicli.com/docs/cli/using-agent-skills/) and [Google Antigravity](https://antigravity.google/docs/skills/), install once in the shared user skills directory.

```sh
git clone https://github.com/tnkling/etsy-listing-skill.git "$HOME/.agents/skills/etsy-listing-skill"
```

For [Claude Code](https://code.claude.com/docs/en/skills), use its personal skills directory.

```sh
git clone https://github.com/tnkling/etsy-listing-skill.git "$HOME/.claude/skills/etsy-listing-skill"
```

Start a new session. Ask for the skill by name, use `$etsy-listing-skill` in Codex or `/etsy-listing-skill` in Claude Code. For other [Agent Skills](https://agentskills.io/) clients, place the extracted `etsy-listing-skill` folder from the Claude download in the client’s skills directory. Tools and supported features vary by client.

## Try it

Attach a product photo or paste your current listing. Include what the buyer receives, target market, materials or file details, and options. Redact customer information from shop data.

> Use the Etsy Listing Skill to research comparable US Etsy listings for my one-page A4 printable weekly meal planner with a grocery column. It’s a non-editable PDF instant download. Write the listing and explain which search terms you chose.

> Use the Etsy Listing Skill to audit these tags against my category, attributes and shop search terms. Preserve phrases that brought orders and show which tags overlap.

> Use the Etsy Listing Skill to compare my listing with these three links. What questions do other sellers answer before I do? Rewrite just my opening paragraph.

> My custom portrait needs one pet photo and an optional name. Suggest the fewest buyer fields, write the prompts and show what happens when the name is blank.

## How it works

Full drafts start with research from permitted sources by default. The agent looks for close substitutes, checks visible item-level demand signals and links to the examples it used. It uses [Etsy’s keyword guidance](https://www.etsy.com/seller-handbook/article/382774281517) to distribute phrases across fields, then reviews tag coverage and checks lengths.

Public pages can be incomplete. Review counts cannot establish sales rankings, and suggested tags are original candidates. Say “skip web research” to use only your inputs.

The optional Python 3 checker runs offline without dependencies. It checks field lengths, tag overlap and [buyer input settings](references/buyer-inputs.md). Without Python, the assistant can review these manually. Writing and checking copy requires no Etsy API key. Always verify claims and shop-specific controls before publishing.

Install `publisher/requirements.txt` in a virtual environment. Run `python3 -m unittest discover -s tests` for offline tests using simulated Etsy responses and `python3 tools/package.py` to build all three archives in `dist/`.

Independent project, unaffiliated with Etsy. Released under the [MIT License](LICENSE).
