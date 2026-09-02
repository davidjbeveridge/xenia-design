# Copy-polish protocol

## Required inputs

- Rendered surface or runtime copy inventory.
- Product facts and supported claims.
- Audience and primary job.
- Existing voice rules.
- Fixed legal, compliance, product, and customer language.
- Character or container constraints where known.

## Copy roles

| Role | Primary test |
|---|---|
| Heading | Does it identify the object, job, or meaningful outcome? |
| Supporting text | Does it add mechanism or context rather than adjectives? |
| Primary CTA | Can the user predict what happens? |
| Navigation | Is the destination conventional and findable? |
| Form label | Is the requested information unambiguous? |
| Helper text | Does it prevent a likely error? |
| Error | Does it state what happened and a valid recovery path? |
| Empty state | Does it explain why the state is empty and the next useful action? |
| Confirmation | Does it confirm the object/action and any next step? |
| Proof | Is the claim attributable and supported? |

## Rewrite method

For each material string:

1. State the factual proposition in plain language.
2. Name the user, object, action, or mechanism that makes it specific.
3. Remove adjectives that do not add a testable distinction.
4. Prefer a concrete verb over a noun phrase.
5. Remove adjacent repetition.
6. Fit the string to its UI role and container.
7. Compare it against the protected source of truth.

## Examples

| Weak | Stronger pattern |
|---|---|
| Unlock powerful insights | Compare fills, slippage, and risk across every run |
| Get started | Create a paper strategy |
| Seamlessly manage your workflow | Review, approve, and publish from one queue |
| AI-powered recommendations | Recommendations cite the source event and confidence level |
| Something went wrong | We could not save this rule. Your edits are still here; retry or copy them. |

Examples illustrate specificity only. Do not reuse claims that are not true for the product.

## Fit checks

- Test narrow viewport and 200% zoom.
- Allow for longer translated strings when localization is expected.
- Do not use truncation to hide essential action or error meaning.
- Preserve programmatic accessible names after icon-only or shortened visual labels.
- Recheck headings after subtraction; copy may now repeat imagery or neighboring text.
