# Counting leads and deals

## Statuses

`list_leads`: `new`, `contacted`, `no_response`, `appointment_proposed`, `appointment_booked`, `no_show`, `deal_pending`, `nurturing`, `closed_won`, `disqualified`.

`list_deals`: `won`, `pending`, `trial_pending`, `lost`.

Any other value is refused with `invalid_status`. Use these values only.

## How many at each step

One call: `list_leads` with `limit: 1`. `countByStatus` gives the number of leads at every status, the won ones included, and `totalAllStatuses` their sum. Archived leads are never counted. Without dates, it is the state of the day, whatever the day the leads came in: not a conversion rate.

The deals: one call per status with `limit: 1`, and read `total`.

## Over a period

`list_leads` with `startDate` and `endDate` keeps the leads created over those days of the account: the list, `total` and `countByStatus` alike, and `period` gives the days read. `countByStatus` then says, in one call, what the leads of the period have become. A call without a status leaves the won leads out of the list and of `total`, never out of `countByStatus`.

`list_deals` takes no date. Read it with `limit: 100` and `page: 1`, then `2`, and so on: deals come newest first by `closedAt`. Stop at the first row before the period, or when the rows read reach `total`. Say it when you stop before the end.

A `pending` or `trial_pending` deal is not a sale. `totalAmount` is the amount booked and `cashCollected` the money kept, refunds deducted. Both are in the `currency` of the deal, not in cents: never add two currencies.

## By source

Read the leads of the period with the same dates, `limit: 100`, page by page until the rows read reach `total`, and group them by `source`. Then match the deals on `leadId`. A deal without `leadId` has no source here: count it apart.

## Who to call first

The open leads of one status, with `fullName`, `source`, `createdAt` and `updatedAt`. `updatedAt` is the last change of the lead, not the day it entered the status. The order is the user's: oldest first unless they say otherwise.

## How one lead came

`get_attribution_journey` with the id of the lead. It holds clicks and visits, and no touchpoint means no tracked visit. A few journeys illustrate, they prove nothing.

## Changing the CRM

`transition_lead` moves one lead by one step, `create_deal` records a sale with its amount in cents. Show the lead, its current status and the change, and wait for a yes on each one.
