# Worksheet: prepared by automated reading, NOT hand-checked, not ground truth

Nothing here is in `dev.json` or `heldout.json`. Every line must be checked against the live page by a person before use.

- Accessed: 2026-12-23 for all entries.
- Method: each page or PDF was downloaded and converted to text. Text in double quotes was matched character for character against that text, with line breaks and runs of spaces collapsed to one space. Conversion can still differ from what the browser shows.
- "not on page" means not seen in the downloaded text of that one page. Linked pages, product lists and images were not read.
- No values or statuses are filled in. "related" lines are pointers for your judgement, not the term itself.

## How to check and copy into dev.json (a few minutes per entry)

1. Open the URL. Take a screenshot and keep it outside the repo. If the page differs from this sheet, the page wins.
2. For `ad_text`, copy from the page itself: the offer block from the "from" phrase to the "to" phrase, plus its footnotes. Make sure every snippet you use is inside it.
3. Search the page (Ctrl+F) for each quote. Also look for terms marked "not on page".
4. Fill the slot named in the entry: `url`, `source_title`, `offer_date` (the page date; if none, the date you saw it), `collected_on`, `ad_text`.
5. For each field set `status` (`stated`, `missing`, `ambiguous`). For `stated`, add `value` and the exact `snippet`. Money as amounts, `bank_rate` and `apr` as fractions, `interest_type` as `deferred` or `waived`. A missing term is never 0.
6. A second person checks each field and records `checked_by` and `checked_on`.
7. Run `python -m bench.run` and fix any problems it reports for the filled slots.

Decide once, and apply to every entry: what counts as `price` (a minimum purchase is listed here as related only), whether an EMI-only instant discount counts as `cash_discount`, and how to mark lists of tenures (likely `ambiguous`).

## Split rule

All entries below are for `dev` only. They have been read by automated tooling, so none of them, and no other offer on the same page, may go into `heldout.json`.

## dev-01 (IN): American Express India: OPPO EMI offer terms

- URL: https://www.americanexpress.com/content/dam/amex/en-in/benefits/OPPO_TnCs_JAS.pdf
- Page date: "Offer is valid from 1st July 2026 to 30th September 2026 (both days included)."
- Accessed: 2026-12-23
- ad_text: from "OPPO EMI Offer Construct" to "Cancellation/Return/Exchange policy"
- Note: Offer dates have passed. The model table (A, F, Reno, K, Find series) gives different No Cost tenures per series.

- [ ] `price`: not on page
  - related: "To check eligible model(s) and instant discount/cashback, minimum transaction amount click here."
- [ ] `months`: "Offer is applicable on No Cost EMI of 3-,6-, 9- months EMI tenure."
  - "Offer is applicable on all standard EMI tenures – 3,6,9,12,18 and 24 months."
- [ ] `fee`: "Cardmember needs to pay a processing fee of Rs. 199 + taxes as applicable on all EMI transaction(s) converted at Point of Sale online or in-store."
  - related, not an upfront fee: "In case of foreclosure of an EMI transaction, a one-time fee of 3% + taxes on the outstanding balance will be applied."
- [ ] `bank_rate`: "Interest rate for Point of Sale for all merchants will be 14% per annum on 3, 6, 9, 12 months and 15% per annum on 18 and 24 months EMI tenure."
- [ ] `cash_discount`: not on page
  - related, discount tied to paying by EMI (not for paying cash): "Instant discount/cashback up to 10% upto Rs.17000 on EMI transactions done on Pine Labs & Paytm terminals at the OPPO outlets & Multi Brand outlets where the eligible product(s) is/are available."

## dev-02 (IN): American Express India: HP EMI offer terms

- URL: https://www.americanexpress.com/content/dam/amex/en-in/benefits/HP_TnCs_Dec26.pdf
- Page date: "Offer is valid from 16th December 2026 to 31st December 2026 (both days inclusive)."
- Accessed: 2026-12-23
- ad_text: from "Offer Construct1" to "cancellation/return/exchange policy."
- Note: The PDF holds two constructs: 1 to 15 Dec (over) and 16 to 31 Dec (current). Check the slab table by eye; its rows did not extract cleanly.

- [ ] `price`: not on page
  - related: the page has a transaction slab table (amounts of purchase, not one product price)
- [ ] `months`: "Offer is also applicable on No Cost EMI tenures of 3,6,9 or 12 months."
  - "Offer is applicable and valid on EMI tenures of 3, 6, 9, 12, 18 or 24 months, Kindly check product list here for applicable tenures."
- [ ] `fee`: "Card Member needs to pay a processing fee of Rs. 199 + taxes as applicable on all EMI transaction(s) converted at Point of Sale online or in-store."
  - related, not an upfront fee: "In case of foreclosure of an EMI transaction, a one-time fee of 3% + taxes on the outstanding balance will be applied."
- [ ] `bank_rate`: "Interest rate for Point of Sale for all merchants will be 14% per annum on 3, 6, 9, 12 months and 15% per annum on 18 and 24 months EMI tenure."
- [ ] `cash_discount`: not on page
  - related, discount tied to paying by EMI: "Offer Construct2: Get instant discount/cashback up to Rs.18,000* on HP Laptops/Desktops on EMI transactions done on PineLabs and Paytm terminals and on HP website"

## dev-03 (IN): American Express India: Lenovo EMI offer terms

- URL: https://www.americanexpress.com/content/dam/amex/en-in/benefits/LenovoTnCs_Dec26.pdf
- Page date: "Offer valid from 1st December’26 to 31st December’26 (both days included)."
- Accessed: 2026-12-23
- ad_text: from "Lenovo EMI Offer Construct" to "Cancellation/Return/Exchange policy"

- [ ] `price`: not on page
  - related: "The offer is applicable only on purchase of one eligible product of the minimum transaction value on a single bill."
- [ ] `months`: "Offer is applicable on No Cost EMI for 3,6, 9 and 12 months tenure."
- [ ] `fee`: "Card Member needs to pay a processing fee of Rs. 199 + taxes as applicable on all EMI transaction(s) converted at Point of Sale online or in-store."
  - related, not an upfront fee: "In case of foreclosure of an EMI transaction, a one-time fee of 3% + taxes on the outstanding balance will be applied."
- [ ] `bank_rate`: "Interest rate for Point of Sale for all merchants will be 14% per annum on 3, 6, 9, 12 months and 15% per annum on 18 and 24 months EMI tenure."
- [ ] `cash_discount`: not on page
  - related, discount tied to paying by EMI: "Up to ₹18000 instant discount/cashback on EMI transactions completed on Pine Labs and Paytm Terminals."

## dev-04 (IN): American Express India: Vivo EMI offer terms

- URL: https://www.americanexpress.com/content/dam/amex/en-in/benefits/Vivo_TnCs_Dec26.pdf
- Page date: "Offer is valid from 1st December’26 to 31st December’26 (both days included)."
- Accessed: 2026-12-23
- ad_text: from "Vivo EMI Offer Construct" to "Cancellation/Return/Exchange policy"

- [ ] `price`: not on page
- [ ] `months`: "Offer is applicable on No Cost EMI of 3, 6, 9 or 12-months EMI tenure."
- [ ] `fee`: "Card Member needs to pay a processing fee of Rs. 199 + taxes as applicable on all EMI transaction(s) converted at Point of Sale online or in-store."
  - related, not an upfront fee: "In case of foreclosure of an EMI transaction, a one-time fee of 3% + taxes on the outstanding balance will be applied."
- [ ] `bank_rate`: "Interest rate for Point of Sale for all merchants will be 14% per annum on 3, 6, 9, 12 months and 15% per annum on 18 and 24 months EMI tenure."
- [ ] `cash_discount`: not on page
  - related, discount tied to paying by EMI: "Instant discount/cashback up to 10% on EMI transactions done on Pine Labs & Paytm terminals at the vivo outlets & Multi Brand outlets where the eligible product(s) is/are available."

## dev-05 (IN): American Express India: Bosch and Siemens EMI offer terms

- URL: https://www.americanexpress.com/content/dam/amex/en-in/benefits/BoschnSiemens_TnCs_Dec26.pdf
- Page date: "Offer valid from 1st December 2026 to 31st December 2026 (both days included)."
- Accessed: 2026-12-23
- ad_text: from "Bosch & Siemens EMI Offer Construct" to "Cancellation/Return/Exchange policy"

- [ ] `price`: not on page
  - related: "Minimum transaction value to avail the offer is ₹15,000 inclusive of taxes and exclusive of delivery charges."
- [ ] `months`: "Offer is applicable on No Cost EMI for 3-months tenure."
- [ ] `fee`: "Card Member needs to pay a processing fee of Rs. 199 + taxes as applicable on all EMI transaction(s) converted at Point of Sale online or in-store."
  - related, not an upfront fee: "In case of foreclosure of an EMI transaction, a one-time fee of 3% + taxes on the outstanding balance will be applied."
- [ ] `bank_rate`: "Interest rate for Point of Sale for all merchants will be 14% per annum on 3, 6, 9, 12 months and 15% per annum on 18 and 24 months EMI tenure."
- [ ] `cash_discount`: not on page
  - related, discount tied to paying by EMI: "Up to 20% instant discount/cashback on EMI transactions completed on Pine Labs and Paytm Terminals."

## dev-06 (IN): American Express India: Dyson EMI offer terms

- URL: https://www.americanexpress.com/content/dam/amex/en-in/benefits/Dyson_TnCs_Dec.pdf
- Page date: "Offer is valid from 1st December 2026 to 31st December 2026 (both days included)."
- Accessed: 2026-12-23
- ad_text: from "Dyson Offer details as below" to "Cancellation/Return/Exchange policy"

- [ ] `price`: not on page
  - related: "Minimum transaction amount to be eligible for the offer is Rs. 20,000 inclusive of taxes and exclusive of delivery/assembly charges."
- [ ] `months`: "Offer is applicable on No Cost EMI for 6 months tenure."
- [ ] `fee`: "Card Member needs to pay a processing fee of Rs. 199 + taxes as applicable on all EMI transaction(s) converted at Point of Sale online or in-store."
  - related, not an upfront fee: "In case of foreclosure of an EMI transaction, a one-time fee of 3% + taxes on the outstanding balance will be applied."
- [ ] `bank_rate`: "Interest rate for Point of Sale for all merchants will be 14% per annum on 3, 6, 9, 12 months and 15% per annum on 18 and 24 months EMI tenure."
- [ ] `cash_discount`: not on page
  - related, discount tied to paying by EMI: "Offer: Get 10% instant discount/cashback upto Rs. 3000 on EMI transactions completed on Dyson India online website through PayU terminal and offline at participating store through Pine Labs terminals."

## dev-07 (IN): Apple India: EMI and No Cost EMI terms

- URL: https://www.apple.com/in/shop/browse/financing/terms
- Page date: not on page
- Accessed: 2026-12-23
- ad_text: from "The following terms and conditions apply" to "18 years or over"
- Note: General terms, not one product ad.

- [ ] `price`: not on page
- [ ] `months`: not on page
  - related: "Available No Cost EMI tenures may vary—see https://www.apple.com/in/shop/ways-to-buy for details."
- [ ] `fee`: "Apple does not charge you any processing or convenience fee for the purpose of facilitating an EMI or No Cost EMI payment option. Your eligible card issuer may charge processing and/or convenience fees in accordance with the terms and conditions applicable between you and your eligible card issuer."
- [ ] `bank_rate`: not on page
  - related: "For No Cost EMI, the amount equivalent to the total amount of interest payable on an EMI transaction will be discounted from your total transaction value upon choosing the No Cost EMI payment option."
- [ ] `cash_discount`: not on page

## dev-08 (IN): Apple India education store: EMI and No Cost EMI terms

- URL: https://www.apple.com/in-edu/shop/browse/financing/terms
- Page date: not on page
- Accessed: 2026-12-23
- ad_text: from "The following terms and conditions apply" to "18 years or over"
- Note: Nearly the same wording as dev-07. Consider skipping it: a near-duplicate adds little. The extracted text had joined words (for example "bepresented"); copy from the browser, not from here.

- [ ] `price`: not on page
- [ ] `months`: not on page
  - related: "Available No CostEMI tenures may vary—see https://www.apple.com/in/shop/ways-to-buy for details."
- [ ] `fee`: "Apple does not charge you any processing or convenience fee for the purpose of facilitating an EMI or No Cost EMI payment option. Your eligible card issuer may charge processing and/or convenience fees in accordance with the terms and conditions applicable between you and your eligible card issuer."
- [ ] `bank_rate`: not on page
  - related: "For No Cost EMI, the amount equivalent to the total amount of interest payable on an EMI transaction will be discounted from your total transaction value upon choosing the No Cost EMI payment option."
- [ ] `cash_discount`: not on page

## dev-14 (US): Toro: online sales financing (the 24-month promotion)

- URL: https://www.toro.com/en/financing/toro-online-sales
- Page date: "Offer Valid 11/1/2026 - 1/31/2027"
- Accessed: 2026-12-23
- ad_text: from "0% APR for 24 Months with Equal Monthly Payments" to "Offer Valid 11/1/2026 - 1/31/2027"
- Note: The page lists five promotions; this entry is only the 24-month one. The page also has 'Read More' links that were not opened.

- [ ] `price`: not on page
  - related: "Minimum purchase $3,000."
- [ ] `months`: "0% APR for 24 Months with Equal Monthly Payments"
- [ ] `apr`: "0% APR for 24 Months with Equal Monthly Payments"
- [ ] `interest_type`: not on page
- [ ] `fee`: "Promo fee of $150 will be included in required monthly payments."
- [ ] `monthly_payment`: not on page
- [ ] `cash_discount`: not on page

## dev-15 (US): Synchrony: Husqvarna card promotions (the in-store 24-month offer)

- URL: https://www.synchrony.com/docs/husqvarna-financing-terms.pdf
- Page date: "Promotions effective: September 1, 2026 to October 31, 2026"
- Accessed: 2026-12-23
- ad_text: from "0% Interest for 24 Months*" to "Subject to credit approval"
- Note: Offer dates have passed. Use only the 24-month block and its footnote. Aside: the 48-month block on the same PDF says equal payments for 36 months.

- [ ] `price`: not on page
  - related: "On Purchases of $1,000 or more after discounts of Husqvarna branded products and services made with your Husqvarna credit card between 9/1/2026 and 10/31/2026."
- [ ] `months`: "0% Interest for 24 Months*"
  - "Equal monthly payments required for 24 months."
- [ ] `apr`: "0% Interest for 24 Months*"
  - related, standard rate: "New Accounts as of 9/1/2026: Purchase APR 34.99%."
- [ ] `interest_type`: "No interest will be charged on the amount financed (including related promo fee), and equal monthly payments are required on such balance until it is paid in full."
- [ ] `fee`: "Promo fee of $150 will be included in required monthly payments."
- [ ] `monthly_payment`: not on page
  - related, formula only: "The payments equal the amount financed (including related promo fee) divided by the number of months in the promo period, rounded up to the next cent."
- [ ] `cash_discount`: not on page

## dev-16 (US): Town Appliance: Special Financing

- URL: https://www.townappliance.com/pages/special-financing
- Page date: not on page
- Accessed: 2026-12-23
- ad_text: from "Take Home Your Appliance Now - 0% APR" to "purchases under $499 will not be eligible"
- Note: The candidate URL /pages/klarna now redirects here.

- [ ] `price`: not on page
  - related: "To qualify for 0% APR for 12 months, the minimum purchase is $499."
- [ ] `months`: "Eligible purchases may qualify for 0% APR financing for 12 or 18 months, subject to credit approval and promotional terms."
- [ ] `apr`: "Eligible purchases may qualify for 0% APR financing for 12 or 18 months, subject to credit approval and promotional terms."
- [ ] `interest_type`: not on page
- [ ] `fee`: not on page
- [ ] `monthly_payment`: not on page
- [ ] `cash_discount`: not on page

## dev-17 (US): Ashley: Furniture Financing (the in-store 60-month offer)

- URL: https://www.ashleyfurniture.com/financing
- Page date: not on page
- Accessed: 2026-12-23
- ad_text: from "In-store Only: No interest for 60 months" to "see a sales associate for details"
- Note: The page lists many offers; use only the 60-month block and its ^° footnote. Another block on the page calls it '5 Years special financing' with 'Minimum monthly payments required'.

- [ ] `price`: not on page
- [ ] `months`: "In-store Only: No interest for 60 months"
  - "Equal monthly payments required for 60 months."
- [ ] `apr`: "0% Interest for 5 Years^°"
  - related, standard rate: "New Accounts: As of 7/31/2025 Purchase APR is 34.99%."
- [ ] `interest_type`: "No interest will be charged on amount financed and equal monthly payments are required on promo purchase until it is paid in full."
- [ ] `fee`: not on page
- [ ] `monthly_payment`: not on page
  - related, formula only: "The payments equal the initial amount financed, divided by the number of months in the promo period, rounded up to the next whole dollar."
- [ ] `cash_discount`: not on page

## dev-18 (US): Gary's Furniture: Furniture Financing (12 months)

- URL: https://www.garysfurniture.com/financing
- Page date: not on page
- Accessed: 2026-12-23
- ad_text: from "12 Months Promotional Financing" to "Subject to credit approval."
- Note: The only date seen is the APR date (07/31/2025), which is not an offer date.

- [ ] `price`: not on page
  - related: "on qualifying purchases of $999+ or more with your Synchrony HOME Credit Card."
- [ ] `months`: "No Interest if paid in full within 12 months on purchases of $999.00 or more made with your Synchrony HOME™ Credit Card."
- [ ] `apr`: not on page (no 0% APR wording)
  - related, standard rate: "For New Accounts: As of 07/31/2025, Purchase APR is 34.99%."
- [ ] `interest_type`: "Interest will be charged to your account from the purchase date if the promotional balance is not paid in full within 12 Months."
- [ ] `fee`: not on page
  - related, about the card: "no annual fee"
- [ ] `monthly_payment`: not on page
  - related: "Minimum monthly payments required."
- [ ] `cash_discount`: not on page

## dev-19 (US): Lowe's: 36 equal payments on Samsung appliances

- URL: https://www.lowes.com/pdf/Credit_Promo_V2.pdf
- Page date: "Valid 12/3/26-1/6/27."
- Accessed: 2026-12-23
- ad_text: from "Get 0% APR With 36 Equal Monthly Payments" to "Regular account terms apply to non-promo purchases."
- Note: Short PDF; use the whole text.

- [ ] `price`: not on page
  - related: "on major Samsung appliances $1,999 minimum purchases or more."
- [ ] `months`: "Get 0% APR With 36 Equal Monthly Payments3"
- [ ] `apr`: "Get 0% APR With 36 Equal Monthly Payments3"
  - related, standard rate: "For new accounts: As of 3/7/24, Purchase APR is 31.99% and Penalty APR is 36.99%."
- [ ] `interest_type`: "No interest will be charged, and equal monthly payments are required on promo purchase amount until it is paid in full."
- [ ] `fee`: not on page
- [ ] `monthly_payment`: not on page
  - related, formula only: "The payments equal the initial total promo purchase amount divided by the number of months in the promo period, rounded up to the next whole dollar and may be higher than the payments that would be required if this purchase was a non-promo purchase."
- [ ] `cash_discount`: not on page

## dev-20 (US): Homewise Appliance: Synchrony special financing (12 months)

- URL: https://www.homewiseappliance.com/financing
- Page date: not on page
- Accessed: 2026-12-23
- ad_text: from "Synchrony Special Financing Offers" to "We reserve the right to discontinue or alter the terms of this offer any time."
- Note: Use the Synchrony section only; the Wells Fargo section is a different offer.

- [ ] `price`: not on page
  - related: "Eligible for appliance purchases of $599+"
- [ ] `months`: "No Interest if paid in full within 6, 12, 18 or 24 Months*"
- [ ] `apr`: not on page (no 0% APR wording for this offer)
  - related, standard rate: "New Accounts as of 7/31/2025: Purchase APR 34.99%."
- [ ] `interest_type`: "Interest will be charged to your account from the purchase date if the promotional balance is not paid in full within 6, 12, 18 or 24 months."
- [ ] `fee`: not on page
- [ ] `monthly_payment`: not on page
  - related: "Minimum monthly payments required."
- [ ] `cash_discount`: not on page

## Held-out only: keep unread

These 10 addresses are reserved for `heldout.json`. They were not opened, and no terms from them are recorded here. Search result titles and summaries did show fragments for some (Havertys, Macy's and Bloomingdale's among them), and whether each page loads or still has a live offer is unknown.

Do not open them with any automated tool, and do not paste their text into one, until prompts, ranges and parsers are frozen. Collect them by hand straight into `heldout.json`, and do not tune anything afterwards. Replace any dead link with another page nobody on the project has read. There are 15 slots, so 5 more are needed.

India:
1. https://www.reliancedigital.in/page/ncemi-offer-on-noise-fitness-bands-tc-2608
2. https://www.reliancedigital.in/page/ncemi-offer-on-sda-tc-2602
3. https://www.reliancedigital.in/page/ray-ban-ncemi-offer-tc-2512
4. https://www.americanexpress.com/content/dam/amex/en-in/benefits/Daikin_TnCs_JAS.pdf
5. https://www.americanexpress.com/content/dam/amex/en-in/benefits/Voltas_TnCs_JAS.pdf

US:
6. https://www.havertys.com/financing
7. https://www.bloomingdales.com/customer-service/articles/bloomingdales-special-financing-events
8. https://www.leicacamerausa.com/financing
9. https://www.wengerfurniture.com/promotions/synchrony/synchrony-financing.html
10. https://www.macys.com/customer-service/articles/do-you-offer-financing-for-fine-jewelry-purchases
