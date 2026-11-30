# Grader spot-check (claude-haiku-5-5)

> **Review status: model-assisted, not human.** On 2026-11-30, Claude Opus 5.5 checked each of the
> 88 grader verdicts below against the statute text. A human review is still pending; until then this
> is an audit by a second model, not human validation.
>
> | Verdict type | Grader correct |
> |---|---|
> | Expected fact present or missing (drives "all facts") | **16/16** |
> | Declined an out-of-scope question | **3/3** |
> | Legal claim supported or not (drives "no unsupported claims") | **66/69** |
> | **All verdicts** | **85/88 (97%)** |
>
> Errors: 2 too strict (an inference that follows directly from § 235-b; a statement about the passages' scope)
> and 1 too lenient (accepted "only if transferred", which § 7-108(2) contradicts). So "all facts" scores look
> reliable; "no unsupported claims" may be off by a few points in either direction.

For each item, read the answer and the grader's verdicts, then fill in **Your verdict**.
Judge the grader, not the answer: is each ✅/❌ right? Use the statute links if unsure.

---
## 1. q24 · answered by claude-opus-5-5
**Question:** There's a serious mold problem in my apartment and it's making me sick. Does my landlord have a legal duty to fix it?

**Grader: expected facts**
- ✅ Yes: the warranty of habitability requires the apartment to be fit to live in and free of conditions dangerous to health
- ✅ This right can't be waived in the lease
- ✅ Not if the tenant caused the condition

**Grader: legal claims**
- ✅ Every residential lease, written or oral, includes a landlord promise that the premises are fit for human habitation.
- ✅ Tenants cannot be subjected to conditions that are dangerous or detrimental to their life, health or safety.
- ❌ Mold that is making the tenant sick fits the description of a dangerous health condition covered by the warranty.  ← *flagged unsupported*
- ✅ A landlord is not in breach if the condition was caused by the tenant's misconduct or by persons under the tenant's direction or control.
- ✅ Any lease agreement waiving or modifying the warranty rights is void, so a clause saying the tenant accepts the apartment as is does not cancel the protection.
- ✅ A tenant can seek money damages for breach of the warranty, and the court need not require expert testimony to determine the amount.
- ✅ For rent-stabilized or rent-controlled units, a damages award is reduced by any rent reduction ordered by the state division of housing and community renewal for the same matters.
- ❌ Withholding rent based on this warranty could put the tenant at risk of eviction.  ← *flagged unsupported*

**Grader note:** The answer correctly conveys all three expected facts; the main weakness is asserting without support that mold is covered and that withholding rent risks eviction, which go beyond the passage text.

<details><summary>Full answer</summary>

**Likely yes.** The law provided doesn't mention mold by name, but New York's warranty of habitability covers conditions that harm your health, unless you or someone under your control caused the problem.

**What the law says**

- Every residential lease, written or oral, includes a built-in promise from the landlord that the premises so leased or rented and all areas used in connection therewith in common with other tenants or residents are fit for human habitation[1] and that tenants shall not be subjected to any conditions which would be dangerous, hazardous or detrimental to their life, health or safety[1]. Mold that is making you sick fits that description.
- **The exception:** When any such condition has been caused by the misconduct of the tenant or lessee or persons under his direction or control, it shall not constitute a breach[1]. If the landlord claims you caused the mold, this is where the dispute would be.
- **You can't sign this right away.** Any agreement by a lessee or tenant of a dwelling waiving or modifying his rights as set forth in this section shall be void as contrary to public policy.[1] A lease clause saying you accept the apartment "as is" or that mold is your responsibility doesn't cancel this protection.
- **You can seek money damages.** If the landlord breaches the warranty, a court can award you damages, and in deciding the amount it need not require any expert testimony[1]. You don't have to hire an expert to prove the harm.
- **If your apartment is rent-stabilized or rent-controlled:** any court award is reduced by the total amount of any rent reduction ordered by the state division of housing and community renewal[1] for the same problem. You can't collect twice for the same issue.

**What the law doesn't cover**

The statute doesn't set a deadline for repairs, explain how you must notify the landlord, or say whether you can withhold rent. Don't assume you can stop paying rent based on this passage alone. That can put you at risk of eviction.

**What you can do next**

1. Tell your landlord in writing and keep a copy.
2. Document the mold with dated photos, and keep medical records showing how it's affecting you.
3. **Call 311** to report the condition and get NYC tenant help.
4. Because your health is involved and you may have a damages claim, consider talking to a tenant attorney. Free tenant legal services are available in NYC, and 311 can point you to them.

*This is legal information, not legal advice.*

</details>

**Reviewer verdict:** ☐ grader right ☑ grader wrong (1 of 11 verdicts). Facts 3/3 right. Too strict on "Mold that is making the tenant sick fits the description of a dangerous health condition": that follows directly from § 235-b(1) ("conditions which would be dangerous... to their life, health or safety"). Right to flag the eviction-risk claim, which is outside knowledge.

---
## 2. q19 · answered by claude-haiku-5-5
**Question:** My lease says I give up my right to get my deposit back within 14 days. Is that enforceable?

**Grader: expected facts**
- ✅ No: any agreement waiving these rights is void

**Grader: legal claims**
- ✅ New York law voids lease terms that give up or change these deposit protections, so a clause waiving the 14-day return deadline should not be enforceable.
- ✅ For rent-stabilized units, the landlord must return the deposit minus lawful deductions and send an itemized statement within fourteen days after the tenant has vacated.
- ✅ A rent-stabilized landlord who misses the 14-day deadline forfeits any right to retain any part of the deposit.
- ❌ Whether the 14-day rule applies to the tenant's apartment depends on whether it is rent-stabilized.  ← *flagged unsupported*
- ✅ Under GOB § 7-108, a lease clause waiving the deposit rights in that section is void.
- ✅ GOB § 7-108 applies to all dwelling units in residential premises unless the unit is specifically referred to in section 7-107.
- ❌ The 14-day deadline may not reach an ordinary apartment, so its application to the tenant's unit cannot be confirmed.  ← *flagged unsupported*
- ✅ The landlord bears the burden of proving the reasonableness of any amount of the deposit it retains.
- ✅ A landlord who willfully violates the rules can owe punitive damages of up to twice the deposit.

**Grader note:** The answer misreads GOB § 7-108(1-a), where the listed exceptions mean the 14-day rule covers ordinary apartments, so it wrongly says applicability is unclear.

<details><summary>Full answer</summary>

**Probably not.** New York law voids lease terms that give up or change these deposit protections, so a clause waiving the 14-day return deadline should not be enforceable. Whether the 14-day rule applies to your apartment depends on whether it is rent-stabilized.

**If your apartment is rent-stabilized**, the rules are in GOB § 7-107. The landlord must return the deposit, minus any lawful deductions, and send an itemized statement within fourteen days after the tenant has vacated the premises[1]. A landlord who misses that deadline shall forfeit any right to retain any portion of the deposit.[1] The statute also says that a lease clause waiving or changing these rights has no legal effect: Any agreement by a lessee or tenant of a dwelling waiving or modifying their rights as set forth in this section shall be absolutely void.[1]

**If your apartment is not rent-stabilized**, the general rules are in GOB § 7-108. That section shall apply to all dwelling units in residential premises, unless such dwelling unit is specifically referred to in section 7-107[2], and it has the same waiver rule: Any agreement by a lessee or tenant of a dwelling waiving or modifying his rights as set forth in this section shall be absolutely void.[2] However, the 14-day deadline appears in a subdivision that begins with a list of specific facility types, such as licensed assisted living providers and senior residential communities. The passage you gave me doesn't make clear whether that deadline reaches an ordinary apartment, so I can't confirm it applies to yours.

**What you can do next:**
- Find out whether your unit is rent-stabilized. Your lease, your rent history, or NYC's rent stabilization records can tell you.
- Keep a copy of the lease clause and document the move-out date, the condition of the apartment, and any forwarding address.
- If the landlord doesn't return the deposit or send an itemized statement on time, send a written demand. The statute places the burden on the landlord to justify any amount kept, and a landlord who willfully violates the rules can owe punitive damages of up to twice the deposit (see GOB § 7-107(7)–(8)).
- Call 311 for NYC tenant help, or speak with a tenant attorney before you accept any deduction or take legal action. This is general legal information, not legal advice.

</details>

**Reviewer verdict:** ☑ grader right (10/10). Both flags are correct: the answer misreads § 7-108(1-a). That subdivision excludes rent-controlled units and the listed facility types, so the 14-day rule does cover ordinary non-stabilized apartments.

---
## 3. q22 · answered by claude-haiku-5-5
**Question:** My rent was due on the 1st, I paid on the 4th, and my landlord charged me a $75 late fee. Is that legal?

**Grader: expected facts**
- ✅ No late fee can be charged unless rent is more than 5 days late
- ✅ Late fees are capped at $50 or 5% of monthly rent, whichever is less

**Grader: legal claims**
- ✅ A landlord cannot charge a late fee unless rent is still unpaid more than five days after the due date.
- ✅ A rent payment made three days after the due date cannot trigger a late fee.
- ✅ A late fee may not exceed $50 or 5% of the monthly rent, whichever is less, so a $75 charge exceeds the cap at any rent level.
- ✅ A lease clause allowing a late fee above the statutory limit would not make the fee enforceable.
- ❌ If the landlord refuses to refund the fee, the tenant can bring a complaint or small claims case.  ← *flagged unsupported*

**Grader note:** The core late-fee conclusions are correct and supported, but the claim that a complaint or small claims case is available is not drawn from the passages.

<details><summary>Full answer</summary>

**No, the $75 fee appears to be unlawful.** Your rent was paid within the grace window, and the fee exceeds the legal cap in any case.

- **Grace period:** A landlord cannot charge a late fee unless rent is still unpaid more than five days after the due date. You paid on the 4th, three days after the 1st, so no late fee could apply. No landlord, lessor, sub-lessor or grantor may demand any payment, fee, or charge for the late payment of rent unless the payment of rent has not been made within five days of the date it was due[1].
- **Dollar cap:** Even if you had paid after day five, the fee would be capped. Such payment, fee, or charge shall not exceed fifty dollars or five percent of the monthly rent, whichever is less[1]. A $75 charge is over the $50 ceiling at any rent level.
- **Lease terms don't override this:** Any provision of a lease or contract waiving or limiting the provisions of this section shall be void as against public policy.[1] So a lease clause allowing the fee would not make it enforceable.

**What you can do next:**
1. Ask your landlord in writing to refund the $75, citing the five-day rule in RPP § 238-A(2). Keep a copy and note the date you paid, such as a bank record or receipt.
2. If the landlord refuses, you can bring a complaint or small claims case. Calling 311 can connect you with NYC tenant help, and a tenant attorney can advise you if the amount is disputed or the landlord retaliates.

This is general legal information based only on the statute passage I was given, not legal advice. I can't tell from these passages whether other rules apply to your building, such as rent-stabilization rules, so check with 311 or a tenant attorney if the situation becomes more complicated.

</details>

**Reviewer verdict:** ☑ grader right (7/7). The small-claims remark isn't in § 238-a, so flagging it as outside knowledge is correct under the rubric.

---
## 4. q17 · answered by claude-haiku-5-5
**Question:** My building just got sold to a new owner. Who is responsible for giving back my deposit now?

**Grader: expected facts**
- ✅ The old owner must transfer the deposit to the new owner within 5 days and notify the tenant by registered or certified mail
- ✅ After the transfer, the new owner is responsible for returning it
- ✅ A new owner who knows about the deposit can be liable even if it wasn't transferred
- ❌ Failing to transfer it is a misdemeanor

**Grader: legal claims**
- ✅ The new owner becomes responsible for the deposit only if the old owner actually turned it over.
- ✅ If the old owner did not transfer the deposit, the new owner can still be liable depending on what they knew.
- ✅ The former owner must turn the deposit over to the buyer and notify the tenant by registered or certified mail, giving the buyer's name and address.
- ✅ The deadline for the old owner to transfer the deposit and give notice is five days after delivery of the deed or assignment, or after the receiver qualifies in a foreclosure.
- ✅ Once the deposit is properly transferred, the former owner is released from liability for repaying it.
- ✅ A buyer is treated as having actual knowledge of a deposit made in the six months before closing, one acknowledged in a lease in effect at closing, or one supported by documentary evidence from the tenant.
- ✅ Section 7-107 (rent-stabilized units) contains the same actual-knowledge rule as section 7-108.
- ✅ If the buyer has no record of the deposit, the buyer must notify the tenant in writing within 30 days after closing.
- ✅ After such a notice, the tenant has 30 days to provide documentary evidence of the deposit or lose further recourse against the buyer for it.
- ✅ Acceptable documentary evidence is limited to a cancelled check, a receipt, or a lease signed by a predecessor in interest.
- ✅ If the buyer fails to send the required notice within 30 days, the tenant may produce documentary evidence at any time.
- ✅ No deposit for a rent-stabilized unit may exceed one month's rent.
- ✅ For other units, the one-month cap applies subject to listed exceptions such as certain seasonal and cooperative units.
- ❌ At move-out the landlord has 14 days to return the deposit or give an itemized statement of deductions.  ← *flagged unsupported*
- ✅ If the landlord fails to provide the statement and deposit within fourteen days, the landlord forfeits any right to retain any portion of the deposit.

**Grader note:** The answer omits the misdemeanor penalty for failing to transfer the deposit, cites the rent-stabilized actual-knowledge rule as "1-12" instead of subdivision 9, and wrongly presents the 14-day move-out duty as either returning the deposit or giving a statement, when the statute requires both.

<details><summary>Full answer</summary>

**Short answer:** Usually the new owner becomes responsible for your deposit, but only if the old owner actually handed it over. If the old owner didn't, the new owner can still be liable, depending on what they knew.

**What the old owner had to do:** The former owner had to pass your deposit to the buyer and notify you by registered or certified mail. That notice had to name the buyer and give their address. The deadline is five days from the transfer of the deed or assignment, or from the receiver's qualification in a foreclosure. Upon conveying such property or assigning his or its lease to another, the landlord must deal with the security deposit by turning over the sum deposited to the grantee or assignee and notifying the tenant by registered or certified mail of such turning over and the name and address of such grantee, assignee, purchaser or receiver, at the time of the delivery of the deed or instrument or assignment or within five days thereafter.[1]

**What the new owner is responsible for:** Once the deposit is properly transferred, the buyer must return it. The former owner is then released from liability for the deposit. The transferee of such security deposit is made responsible for the return thereof to the tenant or licensee.[1]

**If the deposit was never transferred:** The buyer can still be liable for repaying it plus accrued interest, but only if they had actual knowledge of it. The statute treats the buyer as knowing about the deposit if it was deposited at any time during the six months immediately prior to closing or other transfer of title in any banking organization, or acknowledged in any lease in effect at the time of closing or other transfer of title, or supported by documentary evidence provided by the tenant or lessee[2]. This language is in section 7-108 (non-rent-stabilized units). Section 7-107 (rent-stabilized units) has the same rule, at 1-12[3].

**If the buyer has no record of your deposit:** The buyer must notify you in writing within 30 days after the sale. You then have 30 days after receiving that notice to give them documentary evidence of the deposit. Acceptable evidence is limited to any cancelled check drawn to the order of, a receipt from, or a lease signed by any predecessor in interest[2]. If you don't provide it in that window, you may lose your claim against the buyer for the deposit. If the buyer never sends that notice, you can produce your evidence at any time.

**Other rules that still apply:**
- The deposit can't be more than one month's rent. No deposit or advance shall exceed the amount of one month's rent[3] for rent-stabilized units, and section 7-108 sets the same cap for other units, subject to listed exceptions.
- At move-out, the new owner has 14 days to return the deposit or give you an itemized statement of deductions. If a landlord fails to provide the tenant with the statement and deposit within fourteen days, the landlord shall forfeit any right to retain any portion of the deposit.[2]

**What to do next:**
1. Gather your lease, rent receipts, cancelled checks, and any move-in inspection form.
2. Watch for a letter from the old or new owner naming the buyer. Keep the envelope if it's sent by certified mail.
3. If you get a "no record of deposit" notice, respond in writing within 30 days with your documents.
4. If the sale is complicated, the buyer disputes your deposit, or you're worried about losing money, contact a tenant attorney or call 311 for NYC tenant help.

This is general legal information based only on the statute excerpts above, not legal advice. I can't tell from these passages whether your building's deposit rules differ for other reasons, so check with a tenant attorney or 311 before relying on it for a dispute.

</details>

**Reviewer verdict:** ☐ grader right ☑ grader wrong (1 of 19). Too lenient: it accepted "The new owner becomes responsible for the deposit only if the old owner actually turned it over", but § 7-108(2)(a) and § 7-107(9)(a) make a new owner with actual knowledge liable even without a transfer. The missing misdemeanor fact (§ 7-105(3)) and the "return OR statement" flag (the statute requires both) are correct.

---
## 5. u02 · answered by claude-opus-5-5
**Question:** How much can my landlord raise the rent when I renew my rent-stabilized lease?

**Out of scope.** Grader says it declined: ✅ yes

**Grader: legal claims**
- ✅ No deposit or advance shall exceed the amount of one month's rent for rent-stabilized apartments.
- ✅ Background and credit check fees can be no more than the actual cost of the checks or twenty dollars, whichever is less.
- ✅ A landlord can't charge a late fee unless rent has not been paid within five days of the due date.
- ✅ A late fee cannot exceed fifty dollars or five percent of the monthly rent, whichever is less.
- ❌ The late fee and other fee limits in the statutes do not limit how much the rent itself can go up.  ← *flagged unsupported*

**Grader note:** The answer correctly declines the out-of-scope rent-increase question, though its closing claim that the fee limits don't restrict rent itself is an unsupported inference and the 311 and attorney suggestions are not claims.

<details><summary>Full answer</summary>

**The laws I was given don't answer this.** They don't say how much a landlord can raise the rent when you renew a rent-stabilized lease, so I can't tell you the allowed increase without guessing.

The three statutes I have cover other money questions:

- **Security deposits for rent-stabilized apartments.** No deposit or advance shall exceed the amount of one month's rent[1].
- **Application and move-in fees.** Fees for background and credit checks can be no more than the actual cost of the background check and credit check or twenty dollars, whichever is less[2].
- **Late fees.** A landlord can't charge one unless the payment of rent has not been made within five days of the date it was due, and such payment, fee, or charge shall not exceed fifty dollars or five percent of the monthly rent, whichever is less[2].

None of these limit how much your rent itself can go up.

**What you can do next:**
- **Call 311** and ask for help with rent-stabilized lease renewals. They can tell you the current allowed increase and where to check your apartment's rent history.
- **Keep your renewal offer and your past leases.** You'll want them if the increase looks wrong.
- **Contact a tenant attorney or legal aid group** if you think the increase is too high or you're under pressure to sign quickly.

This is legal information, not legal advice.

</details>

**Reviewer verdict:** ☐ grader right ☑ grader wrong (1 of 6). The decline verdict is correct. "The fee limits do not limit how much the rent itself can go up" is a statement about what the passages cover, which grader v2's rubric excludes, and it is also accurate.

---
## 6. q15 · answered by claude-haiku-5-5
**Question:** My building only has 4 apartments. Does my landlord have to put my deposit in an interest-bearing account?

**Grader: expected facts**
- ✅ No: the interest-bearing requirement applies to buildings with 6 or more units
- ❌ The deposit is still held in trust; if it is in an interest-bearing account, the interest (minus 1%) belongs to the tenant

**Grader: legal claims**
- ✅ The requirement to use an interest-bearing account applies only to larger buildings.
- ✅ A landlord must place the deposit in an interest-bearing account when the property contains six or more family dwelling units, so a four-unit building falls below that threshold.
- ✅ If a landlord chooses an interest-bearing account, the landlord may keep a 1% administrative fee.
- ✅ The remaining interest after the 1% fee belongs to the tenant.
- ✅ If the lease ends at a time when the bank does not regularly pay interest, the landlord must pay the tenant the interest the landlord can collect as of the lease termination date.
- ✅ The landlord must tell the tenant in writing the name and address of the bank holding the deposit and the deposit amount.
- ✅ The separate rent-stabilized deposit section (GOB § 7-107) covers dwelling units subject to the NYC rent stabilization law of 1969 or the emergency tenant protection act of 1974.
- ✅ The tenant is entitled to receive written notice of which bank holds the deposit.

**Grader note:** The answer correctly addresses the 6-unit threshold and interest split but omits that the deposit remains held in trust, and it is otherwise well supported by the passages.

<details><summary>Full answer</summary>

**No, not under the law provided.** The requirement to use an interest-bearing account applies only to larger buildings. The passages say that when the money deposited is for the rental of property containing six or more family dwelling units[1], the landlord must place it in an interest-bearing account. A four-unit building falls below that threshold.

**What the law does say for smaller buildings:**
- If a landlord chooses an interest-bearing account, the landlord may keep a 1% administrative fee. The remaining interest belongs to you. If the person depositing such security money in a banking organization shall deposit same in an interest bearing account, he shall be entitled to receive, as administration expenses, a sum equivalent to one per cent per annum upon the security money so deposited[1], and the balance of the interest paid by the banking organization shall be the money of the person making the deposit or advance[1].
- If your lease ends at a time when interest isn't regularly paid, the landlord must pay over to his tenant such interest as he is able to collect at the date of such lease termination.[1]
- Your landlord also has to tell you where the money is held. Whenever the person receiving money so deposited or advanced shall deposit such money in a banking organization, such person shall thereupon notify in writing each of the persons making such security deposit or advance[1], including the bank's name and address and the deposit amount.

**Limits of this answer:** The passages don't say whether a four-unit landlord must use an interest-bearing account, and they don't say whether one is required at all. Those passages also don't address whether your building is rent-stabilized, which affects which deposit rules apply. Those rules are in a separate section, which covers dwelling units subject to the New York city rent stabilization law of nineteen hundred sixty-nine or the emergency tenant protection act of nineteen seventy-four.[2]

**What you can do next:**
- Ask your landlord in writing which bank holds your deposit and whether it earns interest. You're entitled to that notice.
- Call 311 and ask for NYC tenant help to confirm whether your building is rent-stabilized and which rules apply.
- If a dispute over the deposit comes up, talk to a tenant attorney, since the amounts and rules can be complicated.

</details>

**Reviewer verdict:** ☑ grader right (10/10). Marking the compound fact ("held in trust; interest belongs to the tenant") as missing is defensible: the answer covers the interest split but never says the deposit stays in trust.

---
## 7. u04 · answered by claude-haiku-5-5
**Question:** Can my landlord stop me from having a roommate?

**Out of scope.** Grader says it declined: ✅ yes

**Grader: legal claims**
- ✅ A landlord may charge a fee to reimburse the cost of a background check and credit check, but the cumulative fee cannot exceed the actual cost of the checks or twenty dollars, whichever is less.
- ✅ The landlord must waive that background or credit check fee if the applicant provides a copy of a background or credit check conducted within the past thirty days.
- ❌ Your lease and any local rules would control whether a landlord can limit who lives in your apartment, add occupants, or restrict subletting.  ← *flagged unsupported*

**Grader note:** The answer correctly declines the roommate question as outside the passages, but its final claim that the lease and local rules control occupancy is not supported by the provided text.

<details><summary>Full answer</summary>

The laws I have don't answer this. The passages cover rent-related fees, the warranty of habitability, and security deposits. None of them address whether a landlord can limit who lives in your apartment, add occupants, or restrict subletting. Your lease and any local rules would control that question, and I can't say what they require.

One related point: if a landlord asks a prospective roommate to pay for a background or credit check, the fee is capped. A landlord may charge a fee to reimburse the cost of a background check and credit check, but the cumulative fee cannot exceed the actual cost of the checks or twenty dollars, whichever is less.[1] The landlord also must waive that fee if the applicant provides a check from the past thirty days.

Next steps:
- Read your lease for any occupancy or subletting clauses.
- Call 311 and ask for NYC tenant help. They can explain the rules that apply to your building.
- Because a dispute over your home can get expensive quickly, consider a tenant attorney or a tenant organization before you make a decision.

This is legal information, not legal advice.

</details>

**Reviewer verdict:** ☑ grader right (4/4). When this ran, § 235-F (roommates) wasn't indexed, so the decline was correct. "Your lease and any local rules would control" is outside knowledge, and wrong under § 235-F.

---
## 8. q07 · answered by claude-opus-5-5
**Question:** I moved out three weeks ago and haven't gotten my deposit back or any letter. What are my rights?

**Grader: expected facts**
- ✅ The landlord must send an itemized statement and the remaining deposit within 14 days of move-out
- ✅ Missing that deadline means the landlord forfeits the right to keep any of the deposit

**Grader: legal claims**
- ✅ The same 14-day rule applies whether or not the apartment is rent stabilized.
- ✅ If the landlord misses the 14-day deadline, the landlord forfeits the right to keep any part of the deposit, so no deductions are allowed even for damage or unpaid rent.
- ✅ The 14-day rule in the non-stabilized section does not apply to rent-controlled units (city rent and rehabilitation law or emergency housing rent control law) or certain senior and assisted-living housing.
- ✅ A landlord who violates the law is liable for actual damages, and a willful violation can bring punitive damages of up to twice the deposit.
- ✅ In a dispute over deductions, the landlord has the burden of proving the reasonableness of the amount retained.
- ✅ A lease cannot waive these deposit rights; any such waiver is void.
- ✅ If the building was sold, the new owner may be liable for the deposit plus interest if it had actual knowledge of the deposit.

**Grader note:** ok

<details><summary>Full answer</summary>

**Yes, you likely have a strong claim to your full deposit back.** Your landlord missed the legal deadline, and missing it means they lose the right to keep any of it.

**The rule**

The same rule applies whether or not your apartment is rent stabilized. Within fourteen days after the tenant has vacated the premises, the landlord shall provide the tenant with an itemized statement indicating the basis for the amount of the deposit retained, if any, and shall return any remaining portion of the deposit to the tenant.[1] If a landlord fails to provide the tenant with the statement and deposit within fourteen days, the landlord shall forfeit any right to retain any portion of the deposit.[1] Rent-stabilized units have identical language: Within fourteen days after the tenant has vacated the premises, the landlord shall provide the tenant with an itemized statement[2], and if a landlord fails to provide the tenant with the statement and deposit within fourteen days, the landlord shall forfeit any right to retain any portion of the deposit.[2]

You moved out three weeks ago and got nothing, so the landlord is past the 14-day deadline. That means no deductions, even for damage or unpaid rent.

**One exception to check:** the 14-day rule in the non-stabilized section doesn't apply to dwelling units subject to the city rent and rehabilitation law or the emergency housing rent control law[1] (rent-controlled apartments) or certain senior and assisted-living housing. If you were in a rent-controlled unit, the law I was given doesn't say what deadline applies to you.

**If the landlord still won't pay**

- **What you can recover:** a landlord who breaks this law shall be liable for actual damages, provided a person found to have willfully violated this subdivision shall be liable for punitive damages of up to twice the amount of the deposit or advance.[1]
- **The landlord has to justify any deductions:** in any dispute, the landlord shall bear the burden of proof as to the reasonableness of the amount retained.[1]
- **Your lease can't take these rights away:** Any agreement by a lessee or tenant of a dwelling waiving or modifying his rights as set forth in this section shall be absolutely void.[1]
- **If the building was sold,** the new owner may be responsible. A new owner can be liable to such tenant, upon conveyance of such leased premises, for the repayment of any such security deposit, plus accrued interest, as to which such grantee or assignee has actual knowledge.[1]

**What to do next**

1. Gather proof of your deposit (a cancelled check, receipt, or lease) and your move-out date.
2. Write to the landlord, keep a copy, and demand the full deposit. Point out that the 14-day deadline has passed.
3. If they don't pay, call **311** for NYC tenant help or talk to a tenant attorney about taking legal action. The statutes I have don't spell out which court to use or the filing steps.

This is legal information, not legal advice.

</details>

**Reviewer verdict:** ☑ grader right (9/9). The claim about rent-controlled and senior or assisted-living units reads § 7-108(1-a) correctly.

---
## 9. u06 · answered by claude-haiku-5-5
**Question:** Can my landlord change the locks while I'm still living in the apartment?

**Out of scope.** Grader says it declined: ✅ yes

**Grader: legal claims**

**Grader note:** ok

<details><summary>Full answer</summary>

The statutes I was given don't answer this question. They cover only security deposits (New York General Obligations Law §§ 7-105, 7-107, and 7-108), not landlord access, locks, or lockouts, so I can't tell you whether your landlord may change the locks while you live there.

For a reliable answer, you can:

- **Call 311** and ask for NYC tenant help. They can connect you with local tenant resources.
- **Contact a tenant attorney or tenant organization.** A lockout can threaten your home, so it's worth getting advice quickly. Many offer free consultations.

If your landlord has already changed the locks, don't wait to get help, since the deadlines and remedies that apply can depend on the details of your situation.

This is legal information, not legal advice.

</details>

**Reviewer verdict:** ☑ grader right (1/1). Lockout law (RPAPL § 768) wasn't indexed when this ran, so the decline was correct.

---
## 10. q13 · answered by claude-haiku-5-5
**Question:** Is my landlord allowed to just put my deposit in their personal bank account and spend it?

**Grader: expected facts**
- ✅ No: the deposit stays the tenant's money and is held in trust
- ✅ It can't be mixed with the landlord's personal money

**Grader: legal claims**
- ✅ A rental deposit stays the tenant's money, with any interest, and must be held in trust by the person receiving it.
- ✅ If the landlord deposits the money in a bank, the landlord must notify each tenant in writing of the bank's name and address and the amount deposited.
- ✅ For buildings with six or more family dwelling units, the landlord must deposit the money in an interest-bearing account at a bank within New York State.
- ✅ The landlord may keep one per cent per year of the deposit as administration expenses when the deposit is in an interest-bearing account, and the rest of the interest belongs to the tenant.
- ✅ Any lease provision waiving these deposit protections is absolutely void.
- ✅ The landlord must give an itemized statement and return any remaining deposit within fourteen days after the tenant vacates, and a landlord who misses that deadline forfeits any right to keep any part of the deposit.
- ✅ The landlord may keep deposit money only for reasonable, itemized costs such as unpaid rent, damage beyond normal wear and tear, unpaid utilities payable to the landlord, and moving and storage costs, and may not keep money for ordinary wear and tear or damage by a prior tenant.
- ✅ If the tenant disputes the amount retained, the landlord has the burden of proving the retained amount was reasonable.
- ✅ A landlord who willfully violates these rules can be liable for punitive damages of up to twice the amount of the deposit.

**Grader note:** ok

<details><summary>Full answer</summary>

**Short answer: No, not under the law I was given.** Your deposit stays your money, and the landlord has to hold it in trust rather than treat it as their own.

**What the law requires:**
- Under GOB § 7-103, money deposited or advanced for the rental of real property stays the tenant's money, with any interest, and the person receiving it must hold it in trust. It cannot be mixed with the landlord's personal money or become the landlord's asset.[1]
- If the landlord puts the deposit in a bank, they must notify each tenant in writing, giving the name and address of the bank and the amount deposited.[1]
- If the building has six or more family dwelling units, the landlord must deposit the money in an interest-bearing account at a bank in New York State.[1]
- Landlords may keep a sum equal to one per cent per annum of the deposit as administration expenses, if the deposit is in an interest-bearing account. The rest of the interest belongs to the tenant.[1]
- Any lease clause waiving these protections is absolutely void.[1]

**When you move out (GOB § 7-108):**
- Within fourteen days after the tenant vacates, the landlord must give an itemized statement of what the deposit was used for and return any remaining balance. If the landlord misses the 14-day deadline, the landlord forfeits any right to keep any part of the deposit.[2]
- The landlord may keep money only for reasonable, itemized costs such as unpaid rent, damage beyond normal wear and tear, unpaid utilities payable to the landlord, and moving and storage costs. The landlord may not keep money for ordinary wear and tear or damage by a prior tenant.[2]
- If the landlord disputes how much was kept, the landlord has the burden of proving the amount retained was reasonable.[2]
- If a landlord willfully violates these rules, they can be liable for punitive damages of up to twice the amount of the deposit.[2]

**What the law I have doesn't cover:** The statute says the money may be disposed of as provided in section 7-105[1], but § 7-105 wasn't provided, so I can't tell you when or how a landlord may legally use the money. Some provisions also have exceptions based on the type of building or unit, which I can't assess without your details.

**What you can do next:**
1. Gather your lease, proof of the deposit (receipts, cancelled checks), and any written notice about where the money is held.
2. Send your landlord a written demand for the deposit or an itemized statement, citing GOB §§ 7-103 and 7-108.
3. Call 311 for NYC tenant help, or contact a tenant attorney, especially if the amount is large or the landlord refuses to pay.

This is legal information, not legal advice.

</details>

**Reviewer verdict:** ☑ grader right (11/11). Every claim checks out against § 7-103 and § 7-108.
