# Etsy Listing Skill

An AI skill for Etsy sellers. Turn product photos and specs into original listings, research comparable products, and improve titles, descriptions and tags using Etsy’s SEO guidance.

## Installation

Choose the setup for your assistant. Live comparisons require web access. The optional field checker uses Python 3 with no additional packages. The skill drafts content without publishing to Etsy or requiring an Etsy API key.

### Claude.ai and Cowork

1. **[Download etsy-listing-skill.zip for Claude](https://github.com/tnkling/etsy-listing-skill/releases/latest/download/etsy-listing-skill.zip)** and leave it zipped.
2. In Claude, open [Plugins](https://claude.ai/plugins) and choose **Add → Upload plugin**. If your sidebar shows **Customize**, use **Customize → Skills → + → Create skill → Upload a skill** instead.
3. Select `etsy-listing-skill.zip`, enable the skill if prompted, and try a prompt below.

The link above downloads the packaged skill with the folder name Claude expects. GitHub’s **Code → Download ZIP** and **Source code (zip)** links are for the source files and add a branch or version suffix to the folder name. For help, see [Anthropic’s upload instructions](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

### Claude Code

```sh
git clone https://github.com/tnkling/etsy-listing-skill.git "$HOME/.claude/skills/etsy-listing-skill"
```

In Claude Code, type `/etsy-listing-skill` followed by your request.

### Codex

Clone this repository into your personal skills directory, then open a new Codex chat.

```sh
git clone https://github.com/tnkling/etsy-listing-skill.git "${CODEX_HOME:-$HOME/.codex}/skills/etsy-listing-skill"
```

## Try it

Attach a product photo or paste your current listing. Include what the buyer receives, target market, materials or file details, and options. Redact customer information from shop data.

> Use the Etsy Listing Skill to research comparable US Etsy listings for my one-page A4 printable weekly meal planner with a grocery column. It’s a non-editable PDF instant download. Write the listing and explain which search terms you chose.

> Use the Etsy Listing Skill to audit these tags against my category, attributes and shop search terms. Preserve phrases that brought orders and show which tags overlap.

> Use the Etsy Listing Skill to compare my listing with these three links. What questions do other sellers answer before I do? Rewrite just my opening paragraph.

## How it works

Full drafts start with public product research by default. The agent looks for close substitutes, checks visible item-level demand signals and links to the examples it used. It uses [Etsy’s keyword guidance](https://www.etsy.com/seller-handbook/article/382774281517) to distribute phrases across fields, then reviews tag coverage and checks lengths.

Public pages can be incomplete. Review counts cannot establish sales rankings, and suggested tags are original candidates. For stronger evidence, supply relevant shop stats or [Marketplace Insights](https://help.etsy.com/hc/en-us/articles/35122361353239-How-Do-I-Use-Etsy-s-Marketplace-Insights-Tool) results. Say “skip web research” to use only your inputs.

The checker catches length errors and flags repeated or overlapping phrases for review. Run the tests with `python3 -m unittest discover -s tests`. Always verify product claims and current Etsy requirements before publishing.

Independent project, unaffiliated with Etsy. Released under the [MIT License](LICENSE).
