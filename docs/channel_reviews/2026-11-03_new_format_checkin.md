# New-format Shorts check-in — 2026-11-03

Scheduled check-in (set Oct 12): compare the new-format Shorts (public from Oct 10) with the old catalog, then recommend keep / pause / double per channel. Data from YouTube Studio, read 2026-11-03; analytics window Oct 6 – Nov 2 (28 days). No settings were changed.

## Results (17 public Shorts per channel, Oct 10 – Oct 26)

| Channel | Median views/Short | Average | Range | Subscribers (28 days) | Old baseline |
| --- | --- | --- | --- | --- | --- |
| NDCH Finance | 52 | 58.5 | 2 – 163 | +2 (now 2) | old Shorts 0 – 9 views (now private) |
| NDCH Tech | 4 | 8.2 | 0 – 30 | no change (2) | old Shorts 0 – 4 views (now private) |
| NDCH Luxury | 4 | 4.6 | 0 – 12 | no change (35) | kept Shorts Sep 3 – 20: median 67, 37 – 841 |

Channel totals, last 28 days: Finance 1,002 views (+999% vs previous 28 days); Tech 151 (+439%); Luxury 110 (about the same).

- **Finance:** the new format works here. The first four days were near zero (2 – 25), then Oct 14 – 24 ran 43 – 163 views per Short.
- **Tech:** better than the old catalog, but far under the ~50 views/Short line.
- **Luxury:** the new format is much worse than the old Luxury Shorts that were kept public (median 4 vs 67).

## Uploads have stopped since Oct 27

Every Daily Upload run since 2026-10-27 has failed (last success Oct 26), so no channel has posted for a week and views have fallen to about zero. The self-hosted Windows runner refuses to run the workflow's PowerShell setup script: "running scripts is disabled on this system" (PSSecurityException, execution policy). Earnings Report, A/B Test Evaluator and Bandwidth Health Check fail on the same runner.

Fix on the runner machine (not in the repo): allow scripts for the account the runner service uses, e.g. `Set-ExecutionPolicy -Scope LocalMachine RemoteSigned` in an elevated PowerShell, or check whether a Windows update or Group Policy reset it.

## Recommendations (by the agreed rule of thumb)

| Channel | Recommendation | Setting |
| --- | --- | --- |
| Finance | Keep at 1/day once uploads work again | none |
| Tech | Pause | `publishing.paused: true` in youtube/channels/tech.yaml |
| Luxury | Don't double; pause the new format, or switch Luxury back to the format of its kept Shorts | `publishing.paused: true` in youtube/channels/luxury.yaml, or a format change |

Pending the owner's OK; nothing changed yet.
