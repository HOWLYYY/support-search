# Label review

Reading copy of `data/queries.json`. The benchmark reads `data/queries.json` only. Editing this file does not change any score. Change a grade in `data/queries.json`, then regenerate:

```bash
PYTHONPATH=src python scripts/export_review.py
```

Synthetic labels written with the corpus. Not a human-reviewed gold set. Unjudged tickets count as grade 0. Grades: 3 right cause and action, 2 practically useful, 1 adjacent topic, 0 irrelevant. Candidates were the ticket that states the cause plus the closest hard negative the author could name. data/queries.json is the only judgment source for the benchmark. data/review.md is generated from it and is not scored. The graded queries do not include deliberate typos. Negative queries are listed separately and are not part of nDCG.

Grades: 3 right cause and action, 2 practically useful, 1 adjacent topic, 0 irrelevant. Tickets that are not listed are treated as 0.

The 50 graded queries contain no deliberate typos. Typo probes live in `data/typo_probes.json` and are not scored. The negative queries at the bottom have no relevant ticket and are not part of nDCG. Search has no abstention threshold, so those queries still return nearest tickets. Check that with `PYTHONPATH=src python scripts/check_negatives.py`.

## D01 (dev, holiday-settlement)

The transfer says completed but my shop hasn't received anything

- T-SET-01 grade 3: Settled payout is waiting on a holiday clearing window.
- T-SET-03 grade 1: Also a payout the merchant did not expect, but the action is a negative balance on the next payout.
- T-SET-19 grade 2: Also a holiday delay, on the merchant's bank rather than our clearing calendar.

## D02 (dev, holiday-settlement)

Payout marked settled on Friday and the balance still has not moved after a long weekend

- T-SET-01 grade 3: Friday settlement held for a Monday public holiday.
- T-SET-37 grade 2: A scheme holiday also delays a payout, with a different calendar.

## D03 (dev, doc-4412)

DOC-4412

- T-KYC-01 grade 3: DOC-4412 means the machine-readable line was cropped.
- T-KYC-02 grade 1: Another document code, DOC-4408, for an expired passport.

## D04 (dev, doc-4412)

Passport photo was cropped and the check returned a document code

- T-KYC-01 grade 3: Cropped passport missing the machine-readable line.
- T-KYC-04 grade 1: Photo problem, but it is glare on the date of birth, not a crop code.

## D05 (dev, double-click)

Customer clicked pay twice and we captured two charges for one cart

- T-PAY-01 grade 3: Two captures from a double click; refund the duplicate.
- T-PAY-08 grade 2: Also two captures, caused by an error page rather than a second click.

## D06 (dev, double-click)

Spinner made the shopper press the button again

- T-PAY-01 grade 3: Second click during the spinner created a second capture.
- T-PAY-13 grade 1: Two charges, but one is a tip, not a second checkout.

## D07 (dev, staff-role)

Refund button is missing for a staff user

- T-ACC-02 grade 3: Analyst role is read only; an owner must refund.
- T-ACC-10 grade 1: Analyst form is disabled, but for the IBAN, not the refund button.

## D08 (dev, staff-role)

Analyst can open the payment and cannot send money back

- T-ACC-02 grade 3: Read-only analyst cannot refund a captured payment.
- T-ACC-15 grade 1: A hidden control, but it is the audit export.

## D09 (dev, test-mode)

Live card numbers are declined on a new shop

- T-ONB-02 grade 3: The shop is still in test mode.
- T-ONB-14 grade 1: A live key exists too early; the symptom is also a decline, for a different reason.

## D10 (dev, test-mode)

Dashboard shows a test badge and real cards fail

- T-ONB-02 grade 3: Test badge and a test key decline live cards.
- T-SET-39 grade 1: Test traffic, but the question is a payout of a test balance.

## D11 (dev, minimum-fee)

We were charged a fee even though we processed nothing

- T-FEE-02 grade 3: Contractual monthly minimum while the account stays open.
- T-FEE-19 grade 2: A fee with no processing, billed before the shop went live.

## D12 (dev, minimum-fee)

Zero volume month still has a minimum charge

- T-FEE-02 grade 3: Minimum fee is not a percent of volume.
- T-FEE-15 grade 1: A fee appearing after a free period, which is a trial ending.

## D13 (dev, original-card)

Customer wants the refund in a different bank account

- T-REF-01 grade 3: Card refunds return to the original card.
- T-REF-07 grade 2: Also a request to be paid somewhere else, specifically cash.

## D14 (dev, original-card)

Scheme already accepted the credit back to the paying card

- T-REF-01 grade 3: Acquirer accepted the refund message to the original card.
- T-REF-08 grade 2: Refund accepted but not yet visible at the issuer.

## D15 (dev, void-not-refund)

Cannot refund a payment that is only authorized

- T-REF-02 grade 3: Void the authorization; there is no capture to refund.
- T-PAY-04 grade 2: Authorization problem, but it expired before capture.

## D16 (dev, void-not-refund)

Pending charge and the refund button is rejected

- T-REF-02 grade 3: Still only authorized, so the refund is rejected.
- T-REF-14 grade 2: Refund rejected because it exceeds a partial capture.

## D17 (dev, owner-address)

Beneficial owner form has no home address

- T-ONB-01 grade 3: Residential address is blank; the company address was filled.
- T-ONB-10 grade 1: Address evidence problem, but it is a phone bill.

## D18 (dev, owner-address)

Ownership form has a date of birth and a blank residence

- T-ONB-01 grade 3: Name and date of birth are present and the home address is not.
- T-KYC-05 grade 1: Address document is in the wrong person's name.

## D19 (dev, commercial-interchange)

Fee is higher than the consumer debit example in the contract

- T-FEE-01 grade 3: Commercial rewards interchange is above the consumer example.
- T-FEE-08 grade 2: Helps compare a rate card, but it is blended versus interchange-plus.

## D20 (dev, commercial-interchange)

Rewards card product does not match the signed example

- T-FEE-01 grade 3: The example is not a cap on every card product.
- T-FEE-05 grade 1: A higher fee because the BIN is foreign, not because it is a rewards product.

## D21 (dev, name-mismatch)

Payout stopped because the beneficiary name looks wrong

- T-SET-02 grade 3: Beneficiary name differs from the verified legal name.
- T-SET-12 grade 2: Also a name hold, for a sanctions screen rather than a mismatch with the legal name.

## D22 (dev, name-mismatch)

Friday amount never left and treasury says the account name differs

- T-SET-02 grade 3: Held in the settlement account until the legal name is confirmed.
- T-SET-01 grade 1: Friday payout that did not arrive, because of a holiday.

## D23 (dev, password-lock)

Owner locked out after many password attempts

- T-ACC-01 grade 3: Temporary lock after repeated failures; staff can still sign in.
- T-ACC-08 grade 1: The user cannot sign in, but the account is disabled, not locked.

## D24 (dev, password-lock)

Reset mail is going to the owner and the login is temporarily blocked

- T-ACC-01 grade 3: Lock expires or the owner completes the reset. Do not disable two-factor.
- T-ACC-03 grade 1: Sign-in problem, caused by a replaced phone and the second factor.

## D25 (dev, abandoned-3ds)

Shopper closed the bank challenge window

- T-PAY-02 grade 3: Challenge abandoned; payment stays in requires_action and nothing was captured.
- T-PAY-07 grade 2: Authentication is required, but the integration skipped it rather than the shopper closing it.

## D26 (dev, abandoned-3ds)

3-D Secure never came back and there is no capture

- T-PAY-02 grade 3: Start a new payment; do not capture or refund the abandoned attempt.
- T-PAY-04 grade 1: No capture, because the authorization expired.

## D27 (dev, selfie-mismatch)

Selfie and the document portrait look like different people

- T-KYC-03 grade 3: Face mismatch, not a document-crop code.
- T-KYC-13 grade 2: Portrait problem, specifically a photo of a printed photo.

## D28 (dev, selfie-mismatch)

Customer blames poor lighting for a failed face match

- T-KYC-03 grade 3: Ask for a new selfie in even light.
- T-KYC-09 grade 1: Video failed, but because the audio was muted.

## D29 (dev, negative-balance)

Refund after the payout closed and the next one is smaller

- T-SET-03 grade 3: Shortfall is deducted from the next payout; the closed one is not edited.
- T-SET-15 grade 2: Payout is smaller because refunds in the same period were subtracted.

## D30 (dev, negative-balance)

Merchant balance went negative and a later payout was reduced

- T-SET-03 grade 3: Negative balance rolls into the following payout.
- T-SET-07 grade 1: A smaller payout because of a rolling reserve, not a refund.

## T01 (test, swift-truncation)

Bank put the credit in suspense because the reference was cut off

- T-SET-04 grade 3: Reference truncated at 16 characters and posted to suspense.
- T-SET-34 grade 1: Reference problem, but the accountant reused last month's reference.

## T02 (test, closed-account)

Payout bounced back three days later from a shut account

- T-SET-08 grade 3: Closed account returned the funds; collect a new bank letter.
- T-SET-14 grade 2: Money went to a previous account that is still open.

## T03 (test, sanctions-pause)

One shop is not being paid because the beneficiary name is close to a listed name

- T-SET-12 grade 3: Sanctions screen pause. Do not pay a related account.
- T-SET-02 grade 1: Name problem, but it is a mismatch with the legal name.

## T04 (test, rolling-reserve)

New merchant payout is missing ten percent

- T-SET-07 grade 3: Ten percent rolling reserve releasing after 90 days.
- T-SET-27 grade 2: Reserve increased after fraud reports, not the standard new-merchant hold.

## T05 (test, gift-card-split)

Part of the order was a gift card and cannot go back onto the bank card

- T-REF-09 grade 3: Gift-card portion returns as store credit.
- T-REF-07 grade 1: Customer wants the money somewhere other than the card, as cash.

## T06 (test, chargeback-after-refund)

We refunded the buyer and then a chargeback arrived for the same payment

- T-REF-12 grade 3: Send the refund evidence; do not refund a third time.
- T-REF-25 grade 2: Chargeback after store credit, not after a card refund.

## T07 (test, pci-fee)

Quarterly fee because a security questionnaire expired

- T-FEE-13 grade 3: PCI questionnaire expired; it is not a breach fine.
- T-FEE-06 grade 1: A fee that is not per sale, billed when a dispute opens.

## T08 (test, duplicate-application)

Second application for a company that already has a live shop

- T-ONB-09 grade 3: Same company number is a duplicate, not a new merchant.
- T-ONB-15 grade 1: Wrong entity documents, a franchisee using the franchisor pack.

## T09 (test, old-bank-letter)

Bank letter is from last year and review will not accept it

- T-ONB-06 grade 3: Need a statement from the last 90 days.
- T-SET-08 grade 1: Bank account problem after a payout, not during onboarding.

## T10 (test, expired-passport)

DOC-4408 keeps coming back for the same passport

- T-KYC-02 grade 3: DOC-4408 is an expired passport.
- T-KYC-01 grade 1: A different code, DOC-4412, for a cropped photo.
- T-KYC-15 grade 2: Looks expired only because the date was parsed month-first.

## T11 (test, photocopy)

Customer sent a photocopy and the security features cannot be checked

- T-KYC-12 grade 3: Need a color photo of the original.
- T-KYC-04 grade 1: Photo quality problem caused by glare.

## T12 (test, insufficient-funds)

Issuer declined for insufficient funds and the shopper thinks our risk blocked them

- T-PAY-06 grade 3: Funds decline, not a fraud block.
- T-PAY-12 grade 1: Decline caused by the merchant's own key-entry rule.

## T13 (test, triple-installment)

Three installments were charged as three full prices

- T-PAY-18 grade 3: Refund two captures and leave one.
- T-PAY-01 grade 1: Duplicate captures, from a double click rather than installments.

## T14 (test, sso)

Password form never works because the company uses single sign-on

- T-ACC-04 grade 3: Send them through the identity provider. Do not set a local password.
- T-ACC-01 grade 1: Password failures, but those are real checks that locked the account.

## T15 (test, rolled-key)

Checkout plugin still has the old secret after we rolled the key

- T-ACC-09 grade 3: Paste the new key. Do not roll it again.
- T-ACC-19 grade 1: API authentication failure caused by an IP allow list.

## T16 (test, test-balance)

They want a payout of the number shown on the test dashboard

- T-SET-39 grade 3: Test funds are not in the settlement account.
- T-ONB-02 grade 1: Test mode, but the complaint is live cards being declined.

## T17 (test, tax-form)

Payouts stopped until a new tax form is filed

- T-SET-40 grade 3: Expired tax form. The bank account is fine.
- T-SET-11 grade 1: Tax reduces a payout as withholding, it does not stop all payouts.

## T18 (test, pep-review)

Identity document passed and the person still needs a senior review

- T-KYC-24 grade 3: Politically exposed person. Not a document defect.
- T-KYC-21 grade 2: Extra review because of a watchlist hit on an old address.

## T19 (test, shop-switcher)

Login works but the payments list is empty

- T-ACC-23 grade 3: Shop switcher is on a closed test shop.
- T-ACC-18 grade 2: The shop itself is closed, so new charges stop, but history remains.

## T20 (test, iban-checksum)

Payout was not transmitted because the IBAN checksum failed

- T-SET-09 grade 3: Nothing left the settlement account. Do not override the checksum.
- T-SET-13 grade 2: File rejected before transmission because the BIC was empty. Kept at grade 2: nothing left the account, and the operator adds the BIC and sends that file once. Not grade 3, because the identifier is the BIC and the merchant is not asked to re-enter the IBAN. Not lowered to 1; that choice is disclosed from the saved ranking.

T-SET-13 stays grade 2. The payout also never left the account: the bank file was rejected before transmission, and the operator adds the missing BIC and sends that file once. It is not grade 3, because this query is an IBAN checksum failure and the empty field on T-SET-13 is the BIC, so the merchant is not asked to re-enter the IBAN. The grade was not lowered to 1. Lexical does not rank T-SET-13 in its top 10, and hybrid ranks it at 5. A grade of 2 penalizes lexical for missing it, while hybrid still receives credit at that rank. Recomputing nDCG@10 on this saved test ranking with that grade set to 1 gives lexical 0.9172, semantic 0.8965, and hybrid 0.9156. Lexical Recall@5 moves from 0.875 to 0.900. Wins, ties, and losses stay 9, 8, and 3.

## Negatives

These have no relevant ticket and are not part of nDCG. Do not add judgments here.

- N01: What is the weather in Passau tomorrow
- N02: Recipe for sourdough bread with a long ferment
- N03: Train times from here to Munich this evening
- N04: How do I replace a bicycle inner tube
