# NDCH-Wide Topic Inventory (Phase 3)

**180 candidate topics** -- 10 per proof family x 6 families x 3 channels (Finance, Tech, Luxury). Scored with the real Topic Engine (`youtube/v2/topics.py`'s `TopicCandidate`/`score_candidate()`), using each channel's own `DEFAULT_WEIGHTS` profile -- the same channel-appropriate weighting the engine already ships with, not a new scoring scheme. No scripts have been generated for any of these; this is candidate selection only.

`factual_risk` is a derived qualitative judgment (Low/Medium/Medium-High/High), consistent with `FINANCE_TOPIC_INVENTORY.md`'s and `PROOF_FAMILY_COMPARISON.md`'s conclusions: Calculation and Decision Comparison topics are Low risk (they reduce to a claimed-vs-computed check); Behavioral Systems topics are Medium-High (no citation-quality infrastructure exists yet, per `NDCH_PROOF_ENGINE_V1.md` section 2.5); a handful of jurisdiction/tax-specific clusters are flagged High.


## Finance


### Calculation

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `calc_compound_100mo_20yr` | compound_interest | What $100/month becomes after 20 years | Evergreen | 8 | 7 | Low | **6.37** |
| `calc_mortgage_15_vs_30_total_interest` | mortgage_cost | 30yr vs 15yr mortgage total interest | Evergreen | 8 | 4 | Low | **6.66** |
| `calc_extra_payment_payoff_acceleration` | debt_payoff | What one extra loan payment/yr saves | Evergreen | 7 | 4 | Low | **6.29** |
| `calc_tax_bracket_marginal_myth` | tax_scenarios | Does a raise push your whole income into a higher bracket | Time-sensitive | 7 | 3 | Low | **6.33** |
| `calc_savings_rate_to_freedom` | savings_rate | 10% vs 25% savings rate, years saved | Evergreen | 8 | 4 | Low | **5.83** |
| `calc_investment_return_dollar_cost_avg` | investment_return | DCA vs lump sum | Evergreen | 7 | 5 | Low | **5.42** |
| `calc_total_cost_of_ownership_car` | total_cost_of_ownership | Real all-in car cost | Evergreen | 8 | 4 | Low | **6.4** |
| `calc_break_even_solar_panels` | break_even_math | Solar panel break-even year | Time-sensitive | 7 | 3 | Low | **5.36** |
| `calc_amortization_schedule_reveal` | mortgage_cost | Why early mortgage payments barely touch principal | Evergreen | 7 | 5 | Low | **4.32** |
| `calc_retirement_number_needed` | savings_rate | Retirement number needed | Evergreen | 8 | 4 | Low | **6.06** |

**Family average: 5.90. Strongest topic: `calc_mortgage_15_vs_30_total_interest` (6.66).**


### Decision Comparison

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `dc_rent_vs_buy_breakeven` | housing_decision | Rent vs buy break-even year | Evergreen | 9 | 3 | Low | **7.1** |
| `dc_pay_debt_vs_invest` | debt_vs_invest | Pay debt or invest first | Evergreen | 8 | 3 | Low | **6.57** |
| `dc_roth_vs_traditional_401k` | retirement_decision | Roth vs traditional 401k | Evergreen | 7 | 4 | Low | **5.5** |
| `dc_lease_vs_own_car` | vehicle_decision | Lease vs own a car | Evergreen | 8 | 4 | Low | **5.49** |
| `dc_index_fund_vs_single_stock` | investment_decision | Index fund vs single stock | Evergreen | 8 | 5 | Low | **5.48** |
| `dc_fixed_vs_variable_rate` | mortgage_cost | Fixed vs variable mortgage rate | Time-sensitive | 7 | 4 | Low | **5.36** |
| `dc_cash_vs_financing_purchase` | vehicle_decision | Cash vs financing a purchase | Evergreen | 7 | 4 | Low | **5.1** |
| `dc_insurance_deductible_choice` | insurance_decision | High vs low deductible plan | Evergreen | 7 | 4 | Low | **5.08** |
| `dc_salary_vs_equity_offer` | compensation_decision | Lower salary for equity, when worth it | Evergreen | 7 | 5 | Low | **4.46** |
| `dc_hys_vs_cd` | savings_decision | HYSA vs CD | Time-sensitive | 6 | 5 | Low | **3.97** |

**Family average: 5.41. Strongest topic: `dc_rent_vs_buy_breakeven` (7.1).**


### System Explanation

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `se_how_banks_make_money` | banking_system | How a bank makes money from your deposit | Evergreen | 8 | 3 | Medium | **5.95** |
| `se_how_credit_scores_work` | credit_system | What moves your credit score | Evergreen | 7 | 4 | Medium | **5.34** |
| `se_how_index_funds_operate` | investment_system | What happens inside an index fund | Evergreen | 7 | 4 | Medium | **5.26** |
| `se_how_insurance_pools_risk` | insurance_system | How insurance turns risk into a system | Evergreen | 7 | 3 | Medium | **5.13** |
| `se_how_inflation_erodes_purchasing_power` | inflation_system | How inflation reduces what money buys | Evergreen | 7 | 4 | Medium | **4.99** |
| `se_how_the_market_sets_a_stock_price` | investment_system | Who decides a stock's price | Evergreen | 7 | 3 | Medium | **4.83** |
| `se_how_interest_rates_affect_borrowing` | rate_system | Policy rate to loan rate | Time-sensitive | 7 | 4 | Medium | **4.33** |
| `se_how_student_loan_interest_capitalizes` | debt_system | Unpaid interest becomes principal | Time-sensitive | 6 | 4 | Medium | **4.32** |
| `se_how_taxes_flow_through_a_business` | business_tax_system | Revenue to personal tax bill | Evergreen | 6 | 4 | High | **3.68** |
| `se_how_equity_ownership_works` | ownership_system | What you own with one share | Evergreen | 7 | 5 | Medium | **3.24** |

**Family average: 4.71. Strongest topic: `se_how_banks_make_money` (5.95).**


### Risk and Protection

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `rp_sequence_of_returns_risk` | retirement_decision | Same average return, different retiree outcomes | Evergreen | 7 | 3 | Medium | **6.03** |
| `rp_leverage_amplifies_both_directions` | leverage_risk | Leverage amplifies gains and losses | Evergreen | 7 | 3 | Medium | **5.17** |
| `rp_emergency_fund_exposure` | emergency_fund | Risk reduction from 3 months saved | Evergreen | 7 | 4 | Medium | **4.87** |
| `rp_common_fraud_failure_chains` | fraud_risk | Chain of steps in a common scam | Evergreen | 7 | 4 | Medium | **4.71** |
| `rp_variable_rate_debt_exposure` | mortgage_cost | Exposure if your rate jumps | Time-sensitive | 7 | 4 | Medium | **4.71** |
| `rp_diversification_concentration_risk` | diversification | Concentration risk math | Evergreen | 7 | 4 | Medium | **4.67** |
| `rp_insurance_protection_layers` | insurance_system | Each layer of insurance | Evergreen | 7 | 4 | Medium | **4.59** |
| `rp_identity_theft_exposure_map` | fraud_risk | Where identity theft enters | Evergreen | 7 | 4 | Medium | **4.48** |
| `rp_liquidity_risk_locked_assets` | liquidity_risk | Cash needs vs locked assets | Evergreen | 6 | 5 | Medium | **3.56** |
| `rp_concentrated_investment_risk` | investment_decision | One bad year, concentrated portfolio | Evergreen | 6 | 6 | Medium | **2.48** |

**Family average: 4.53. Strongest topic: `rp_sequence_of_returns_risk` (6.03).**


### Behavioral Systems

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `bf_lifestyle_inflation_after_raises` | spending_behavior | Spending rises with income after a raise | Evergreen | 7 | 4 | Medium-High | **5.45** |
| `bf_anchoring_first_price_seen` | behavioral_bias | First price seen anchors what you'll pay | Evergreen | 7 | 4 | Medium-High | **4.58** |
| `bf_impulse_spending_triggers` | spending_behavior | What triggers an impulse purchase | Evergreen | 7 | 4 | Medium-High | **4.73** |
| `bf_status_consumption_treadmill` | spending_behavior | Why the status item never feels like enough | Evergreen | 7 | 4 | Medium-High | **4.5** |
| `bf_overconfidence_in_stock_picking` | behavioral_bias | Confident stock-pickers, often wrong | Evergreen | 6 | 4 | Medium-High | **4.71** |
| `bf_recency_bias_chasing_returns` | behavioral_bias | Buying whatever just went up | Evergreen | 6 | 4 | Medium-High | **4.58** |
| `bf_mental_accounting_windfalls` | behavioral_bias | Tax refund spent differently than paycheck | Evergreen | 6 | 4 | Medium-High | **4.34** |
| `bf_sunk_cost_fallacy_bad_investments` | behavioral_bias | Hard to sell a losing investment | Evergreen | 6 | 5 | Medium-High | **4.32** |
| `bf_loss_aversion_selling_winners` | behavioral_bias | Selling winners early, holding losers long | Evergreen | 6 | 5 | Medium-High | **4.4** |
| `bf_risk_tolerance_self_deception` | behavioral_bias | Stated risk tolerance vs crash behavior | Evergreen | 6 | 5 | Medium-High | **3.51** |

**Family average: 4.51. Strongest topic: `bf_lifestyle_inflation_after_raises` (5.45).**


### Ownership and Wealth

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `ow_cash_flow_vs_net_worth` | cash_flow | High net worth, still cash-poor | Evergreen | 7 | 4 | Medium | **4.61** |
| `ow_control_vs_access_ownership` | ownership_income | Owning vs having access | Evergreen | 7 | 5 | Medium | **4.05** |
| `ow_business_ownership_equity_stakes` | business_ownership | Owning % of a business | Evergreen | 7 | 4 | Medium | **4.59** |
| `ow_dividend_vs_growth_ownership` | investment_decision | Dividend vs growth stock ownership | Evergreen | 7 | 6 | Medium | **3.43** |
| `ow_real_estate_leverage_and_equity` | real_estate | Mortgage builds equity faster than cash | Evergreen | 7 | 6 | Medium | **3.51** |
| `ow_equity_ownership_vs_labor_income` | ownership_income | Owning-income vs working-income | Evergreen | 7 | 5 | Medium | **3.69** |
| `ow_asset_accumulation_over_decades` | asset_accumulation | Small repeated accumulation compounds | Evergreen | 7 | 5 | Medium | **3.51** |
| `ow_capital_allocation_reinvestment` | capital_allocation | What you do with profit matters most | Evergreen | 6 | 5 | Medium | **3.62** |
| `ow_intellectual_property_as_asset` | ip_asset | Owning an idea, recurring income | Evergreen | 6 | 5 | Medium | **3.3** |
| `ow_royalties_as_recurring_income` | ip_asset | A royalty as ongoing income | Evergreen | 6 | 5 | Medium | **3.3** |

**Family average: 3.76. Strongest topic: `ow_cash_flow_vs_net_worth` (4.61).**


## Tech


### Calculation

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `calc_gpu_throughput_over_training_run` | gpu_performance | GPU tokens/sec over a real training run | Evergreen | 9 | 4 | Low | **6.9** |
| `calc_cloud_vs_local_inference_cost` | inference_cost | Real $/1M tokens: cloud API vs local GPU | Evergreen | 8 | 4 | Low | **6.3** |
| `calc_context_window_cost_scaling` | token_economics | Cost scaling as context window grows | Evergreen | 7 | 4 | Low | **5.68** |
| `calc_ssd_vs_hdd_real_world_speed` | hardware_performance | Real load-time difference, SSD vs HDD | Evergreen | 7 | 5 | Low | **5.11** |
| `calc_battery_degradation_over_charge_cycles` | hardware_lifecycle | Real battery capacity loss over N charges | Evergreen | 7 | 4 | Low | **5.17** |
| `calc_saas_subscription_total_cost_5yr` | subscription_economics | Real 5-year cost of a $20/mo tool | Evergreen | 8 | 4 | Low | **6.3** |
| `calc_api_cost_at_scale` | api_economics | Real cost of an API call at 1M requests/mo | Evergreen | 7 | 4 | Low | **5.68** |
| `calc_render_time_cpu_vs_gpu` | rendering_performance | Real render-time gap, CPU vs GPU | Evergreen | 8 | 4 | Low | **5.62** |
| `calc_bandwidth_cost_over_time` | hosting_economics | Real bandwidth cost as traffic grows | Evergreen | 7 | 5 | Low | **4.67** |
| `calc_break_even_upgrading_hardware` | hardware_upgrade | When a hardware upgrade pays for itself | Time-sensitive | 7 | 4 | Low | **5.17** |

**Family average: 5.66. Strongest topic: `calc_gpu_throughput_over_training_run` (6.9).**


### Decision Comparison

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `dc_local_ai_vs_saas_cost` | ai_tooling_decision | Local AI model vs SaaS subscription, real cost | Evergreen | 9 | 3 | Low | **7.11** |
| `dc_buy_vs_subscribe_software` | software_decision | Buy once vs subscribe, real 3yr cost | Evergreen | 8 | 4 | Low | **5.93** |
| `dc_managed_vs_self_hosted` | infra_decision | Managed cloud service vs self-hosting | Evergreen | 7 | 4 | Low | **5.3** |
| `dc_open_source_vs_paid_tool` | tooling_decision | Free open-source vs paid tool, real tradeoff | Evergreen | 7 | 4 | Low | **4.89** |
| `dc_laptop_vs_desktop_for_dev_work` | hardware_decision | Laptop vs desktop, real cost/performance | Evergreen | 7 | 4 | Low | **4.89** |
| `dc_serverless_vs_dedicated_server` | infra_decision | Serverless vs dedicated server cost crossover | Evergreen | 7 | 4 | Low | **4.89** |
| `dc_extended_warranty_vs_self_insure` | warranty_decision | Extended warranty vs self-insuring a device | Evergreen | 6 | 5 | Low | **3.54** |
| `dc_repair_vs_replace_device` | device_decision | Repair an old device vs replace it | Evergreen | 7 | 4 | Low | **4.89** |
| `dc_fine_tune_vs_prompt_engineer` | ai_tooling_decision | Fine-tuning vs prompting, real cost/benefit | Evergreen | 7 | 4 | Low | **4.44** |
| `dc_vpn_free_vs_paid` | privacy_decision | Free VPN vs paid, real tradeoff | Time-sensitive | 6 | 5 | Low | **3.46** |

**Family average: 4.93. Strongest topic: `dc_local_ai_vs_saas_cost` (7.11).**


### System Explanation

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `se_how_ai_agents_complete_a_task` | ai_system | How an AI agent actually completes a workflow | Evergreen | 8 | 3 | Medium | **6.15** |
| `se_how_search_engines_rank_results` | search_system | How search ranking actually works | Evergreen | 7 | 4 | Medium | **4.65** |
| `se_how_recommendation_algorithms_work` | recommendation_system | How a recommendation engine decides | Evergreen | 7 | 4 | Medium | **4.99** |
| `se_how_encryption_protects_data` | security_system | How your data is actually encrypted | Evergreen | 7 | 4 | Medium | **4.4** |
| `se_how_a_cdn_speeds_up_websites` | infra_system | How a CDN actually speeds things up | Evergreen | 6 | 4 | Medium | **3.89** |
| `se_how_llms_generate_text` | ai_system | How an LLM actually generates the next word | Evergreen | 7 | 3 | Medium | **5.57** |
| `se_how_two_factor_auth_works` | security_system | How 2FA actually stops account takeover | Evergreen | 6 | 4 | Medium | **4.31** |
| `se_how_app_stores_take_their_cut` | platform_system | How app store fees actually flow | Evergreen | 7 | 4 | Medium | **4.55** |
| `se_how_cloud_billing_actually_works` | infra_system | How your cloud bill is actually calculated | Evergreen | 6 | 4 | Medium | **4.24** |
| `se_how_password_managers_secure_you` | security_system | How a password manager keeps you safe | Evergreen | 6 | 4 | Medium | **3.97** |

**Family average: 4.67. Strongest topic: `se_how_ai_agents_complete_a_task` (6.15).**


### Risk and Protection

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `rp_data_privacy_exposure_map` | privacy_risk | Where your data privacy actually leaks | Evergreen | 7 | 4 | Medium | **4.93** |
| `rp_vendor_lock_in_risk` | platform_risk | Real cost of vendor lock-in | Evergreen | 7 | 4 | Medium | **4.65** |
| `rp_single_point_of_failure_risk` | infra_risk | One server, one point of failure | Evergreen | 7 | 4 | Medium | **4.65** |
| `rp_password_reuse_exposure` | security_risk | Real exposure from reusing one password | Evergreen | 7 | 4 | Medium | **4.45** |
| `rp_ai_hallucination_risk` | ai_risk | Where an AI answer can quietly be wrong | Evergreen | 7 | 4 | Medium | **4.65** |
| `rp_open_source_supply_chain_risk` | security_risk | Risk hidden inside an open-source dependency | Evergreen | 6 | 4 | Medium | **3.97** |
| `rp_cloud_outage_exposure` | infra_risk | What actually breaks when a cloud region goes down | Time-sensitive | 6 | 4 | Medium | **3.67** |
| `rp_public_wifi_exposure` | security_risk | Real exposure on public wifi | Evergreen | 6 | 5 | Medium | **3.62** |
| `rp_data_breach_exposure_chain` | security_risk | Chain of steps in a real data breach | Evergreen | 7 | 4 | Medium | **4.45** |
| `rp_backup_failure_exposure` | infra_risk | What happens when your backup wasn't real | Evergreen | 6 | 4 | Medium | **3.82** |

**Family average: 4.29. Strongest topic: `rp_data_privacy_exposure_map` (4.93).**


### Behavioral Systems

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `bf_tool_chasing_novelty_bias` | behavioral_bias | Why devs keep chasing the next new tool | Evergreen | 7 | 4 | Medium-High | **5.22** |
| `bf_automation_overconfidence` | behavioral_bias | Why automation makes people miss real errors | Evergreen | 6 | 4 | Medium-High | **4.38** |
| `bf_notification_addiction_loop` | behavioral_bias | The notification-check behavioral loop | Evergreen | 7 | 4 | Medium-High | **4.52** |
| `bf_subscription_creep` | spending_behavior | Why subscriptions quietly pile up | Evergreen | 6 | 4 | Medium-High | **4.38** |
| `bf_sunk_cost_in_legacy_code` | behavioral_bias | Why bad legacy code doesn't get replaced | Evergreen | 6 | 5 | Medium-High | **3.67** |
| `bf_anchoring_on_launch_price` | behavioral_bias | Why the launch price anchors your judgment | Evergreen | 6 | 4 | Medium-High | **3.96** |
| `bf_overconfidence_in_ai_output` | behavioral_bias | Why people over-trust confident AI answers | Evergreen | 6 | 4 | Medium-High | **4.76** |
| `bf_fomo_in_tech_adoption` | behavioral_bias | Fear of missing out on a new platform | Evergreen | 6 | 4 | Medium-High | **3.59** |
| `bf_status_signaling_via_gadgets` | spending_behavior | Gadgets as status signaling | Evergreen | 6 | 4 | Medium-High | **3.59** |
| `bf_recency_bias_in_tool_reviews` | behavioral_bias | Why the newest review gets too much weight | Evergreen | 6 | 5 | Medium-High | **3.37** |

**Family average: 4.14. Strongest topic: `bf_tool_chasing_novelty_bias` (5.22).**


### Ownership and Wealth

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `ow_platform_ownership_economics` | platform_ownership | What you actually own on someone else's platform | Evergreen | 7 | 4 | Medium | **4.65** |
| `ow_data_ownership_who_owns_it` | data_ownership | Who actually owns the data you generate | Evergreen | 7 | 4 | Medium | **4.65** |
| `ow_open_source_ownership_model` | ip_asset | Who owns an open-source project, really | Evergreen | 6 | 4 | Medium | **3.67** |
| `ow_app_store_ecosystem_control` | platform_ownership | Who controls the app-store ecosystem | Evergreen | 6 | 4 | Medium | **4.02** |
| `ow_domain_name_ownership_value` | ip_asset | A domain name as a real owned asset | Evergreen | 6 | 5 | Medium | **3.44** |
| `ow_saas_equity_vs_customer_ownership` | business_ownership | SaaS equity vs owning your customer base | Evergreen | 6 | 5 | Medium | **3.12** |
| `ow_cloud_credits_as_an_asset` | asset_accumulation | Cloud credits as a real accumulating asset | Time-sensitive | 6 | 5 | Medium | **3.27** |
| `ow_open_source_maintainer_equity` | ip_asset | Does maintaining open source build real equity | Evergreen | 5 | 5 | Medium | **2.94** |
| `ow_api_access_vs_data_ownership` | data_ownership | API access vs actually owning the data | Evergreen | 6 | 5 | Medium | **3.15** |
| `ow_hardware_resale_value_curve` | asset_accumulation | Real resale value curve of tech hardware | Evergreen | 6 | 5 | Medium | **3.6** |

**Family average: 3.65. Strongest topic: `ow_platform_ownership_economics` (4.65).**


## Luxury


### Calculation

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `calc_true_cost_per_wear_designer_bag` | cost_per_use | Real cost-per-wear of a $5,000 bag over 10 years | Evergreen | 9 | 4 | Low | **6.84** |
| `calc_watch_appreciation_vs_depreciation` | asset_appreciation | Which watches actually gain value over time | Evergreen | 8 | 4 | Low | **6.02** |
| `calc_true_cost_of_owning_a_yacht` | cost_per_use | Real annual cost of owning a yacht | Evergreen | 8 | 4 | Low | **6.02** |
| `calc_cost_per_use_luxury_car` | cost_per_use | Real cost-per-drive of a supercar | Evergreen | 8 | 4 | Low | **6.02** |
| `calc_wine_collection_value_over_time` | asset_appreciation | Real value curve of a wine collection | Evergreen | 7 | 4 | Low | **5.08** |
| `calc_true_cost_of_private_club_membership` | cost_per_use | Real annual cost-per-visit of a club membership | Evergreen | 7 | 4 | Low | **4.88** |
| `calc_art_appreciation_real_returns` | asset_appreciation | Real historical return of fine art | Evergreen | 7 | 4 | Low | **4.91** |
| `calc_cost_of_bespoke_vs_ready_to_wear` | cost_per_use | Real cost-per-wear, bespoke suit vs off-the-rack | Evergreen | 7 | 4 | Low | **4.97** |
| `calc_jewelry_resale_value_reality` | asset_appreciation | Real resale value of fine jewelry | Evergreen | 7 | 4 | Low | **4.91** |
| `calc_break_even_owning_vs_chartering` | cost_per_use | Owning vs chartering a yacht, break-even usage | Evergreen | 7 | 4 | Low | **4.99** |

**Family average: 5.46. Strongest topic: `calc_true_cost_per_wear_designer_bag` (6.84).**


### Decision Comparison

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `dc_lease_vs_own_luxury_car` | vehicle_decision | Lease vs own a luxury car, real cost | Evergreen | 9 | 3 | Low | **7.08** |
| `dc_buy_new_vs_pre_owned_watch` | purchase_decision | New vs pre-owned luxury watch, real value | Evergreen | 8 | 4 | Low | **5.83** |
| `dc_own_vs_rent_vacation_property` | property_decision | Own vs rent a vacation property | Evergreen | 7 | 4 | Low | **5.54** |
| `dc_custom_vs_off_the_shelf_luxury` | purchase_decision | Custom-made vs off-the-shelf luxury goods | Evergreen | 7 | 4 | Low | **4.71** |
| `dc_auction_vs_retail_luxury_purchase` | purchase_decision | Auction vs retail, real price comparison | Evergreen | 7 | 4 | Low | **4.71** |
| `dc_membership_club_vs_pay_per_use` | membership_decision | Club membership vs pay-per-use luxury access | Evergreen | 7 | 4 | Low | **4.71** |
| `dc_insure_vs_self_insure_luxury_asset` | insurance_decision | Insure vs self-insure a high-value asset | Evergreen | 6 | 5 | Low | **3.84** |
| `dc_private_jet_charter_vs_fractional` | travel_decision | Charter vs fractional jet ownership, real cost | Evergreen | 7 | 4 | Low | **4.71** |
| `dc_restoring_vs_replacing_a_classic_car` | asset_decision | Restore a classic car vs replace it | Evergreen | 6 | 4 | Low | **4.16** |
| `dc_diamond_vs_alternative_gemstone` | purchase_decision | Diamond vs alternative gemstone, real value | Evergreen | 6 | 5 | Low | **3.96** |

**Family average: 4.92. Strongest topic: `dc_lease_vs_own_luxury_car` (7.08).**


### System Explanation

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `se_how_scarcity_creates_luxury_value` | pricing_economics | How scarcity actually creates luxury value | Evergreen | 8 | 3 | Medium | **6.13** |
| `se_how_luxury_brands_set_prices` | pricing_economics | How a luxury brand actually sets its price | Evergreen | 7 | 4 | Medium | **4.9** |
| `se_how_auction_houses_determine_value` | market_system | How an auction house actually values an item | Evergreen | 7 | 4 | Medium | **4.61** |
| `se_how_a_watch_movement_actually_works` | craft_system | How a mechanical watch movement works | Evergreen | 7 | 4 | Medium | **4.51** |
| `se_how_limited_editions_drive_demand` | pricing_economics | How limited-edition drops actually drive demand | Evergreen | 7 | 4 | Medium | **4.74** |
| `se_how_resale_markets_set_value` | market_system | How a resale/secondary market sets real value | Evergreen | 7 | 4 | Medium | **4.65** |
| `se_how_bespoke_tailoring_process_works` | craft_system | The full bespoke tailoring process, step by step | Evergreen | 7 | 4 | Medium | **4.51** |
| `se_how_provenance_affects_art_value` | market_system | How provenance actually changes an artwork's value | Evergreen | 6 | 4 | Medium | **4.04** |
| `se_how_membership_clubs_stay_exclusive` | pricing_economics | How exclusivity is actually engineered | Evergreen | 6 | 4 | Medium | **4.06** |
| `se_how_diamond_grading_actually_works` | craft_system | How diamond grading actually determines price | Evergreen | 6 | 4 | Medium | **4.04** |

**Family average: 4.62. Strongest topic: `se_how_scarcity_creates_luxury_value` (6.13).**


### Risk and Protection

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `rp_authenticity_risk_luxury_resale` | authenticity_risk | Real risk of buying a counterfeit on resale | Evergreen | 7 | 4 | Medium | **5.02** |
| `rp_depreciation_risk_luxury_car` | depreciation_risk | Real depreciation risk of a luxury car | Evergreen | 7 | 4 | Medium | **4.71** |
| `rp_watch_theft_and_insurance_risk` | theft_risk | Real theft risk and insurance gaps for watches | Evergreen | 7 | 4 | Medium | **4.67** |
| `rp_art_market_liquidity_risk` | liquidity_risk | Why fine art can be hard to sell fast | Evergreen | 6 | 5 | Medium | **3.84** |
| `rp_concentration_risk_single_collectible` | concentration_risk | Risk of one collectible being most of your wealth | Evergreen | 6 | 5 | Medium | **3.84** |
| `rp_climate_controlled_storage_risk` | storage_risk | Real risk of improperly stored luxury assets | Evergreen | 6 | 4 | Medium | **3.91** |
| `rp_grey_market_purchase_risk` | authenticity_risk | Real risk of buying grey-market luxury goods | Evergreen | 6 | 4 | Medium | **3.98** |
| `rp_over_insuring_vs_under_insuring` | insurance_risk | Real cost of over- vs under-insuring an asset | Evergreen | 6 | 5 | Medium | **3.84** |
| `rp_market_trend_risk_collectibles` | trend_risk | Real risk of a collectible trend fading | Evergreen | 6 | 5 | Medium | **3.74** |
| `rp_provenance_fraud_risk` | authenticity_risk | Real risk of fraudulent provenance documents | Evergreen | 6 | 4 | Medium | **4.04** |

**Family average: 4.16. Strongest topic: `rp_authenticity_risk_luxury_resale` (5.02).**


### Behavioral Systems

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `bf_status_consumption_prestige_pricing` | status_signaling | Why a higher price can make something MORE desirable | Evergreen | 8 | 4 | Medium-High | **5.79** |
| `bf_scarcity_perception_bias` | behavioral_bias | Why perceived scarcity changes what we'll pay | Evergreen | 7 | 4 | Medium-High | **5.39** |
| `bf_conspicuous_consumption_signaling` | status_signaling | Buying visible luxury to signal status | Evergreen | 7 | 4 | Medium-High | **4.72** |
| `bf_anchoring_on_luxury_list_price` | behavioral_bias | Why the list price anchors perceived value | Evergreen | 6 | 4 | Medium-High | **4.15** |
| `bf_hedonic_adaptation_to_luxury` | behavioral_bias | Why the new luxury item stops feeling special | Evergreen | 6 | 4 | Medium-High | **4.43** |
| `bf_fomo_limited_drops` | behavioral_bias | Fear of missing a limited luxury drop | Evergreen | 6 | 4 | Medium-High | **3.8** |
| `bf_social_comparison_and_overspending` | behavioral_bias | Social comparison driving real overspending | Evergreen | 6 | 4 | Medium-High | **4.1** |
| `bf_sunk_cost_in_a_collection` | behavioral_bias | Sunk cost keeping a bad collection growing | Evergreen | 6 | 5 | Medium-High | **3.71** |
| `bf_overconfidence_in_collectible_picking` | behavioral_bias | Confident collectible picks, often wrong | Evergreen | 6 | 4 | Medium-High | **3.95** |
| `bf_recency_bias_in_trend_chasing` | behavioral_bias | Chasing whatever trend is newest | Evergreen | 6 | 5 | Medium-High | **3.36** |

**Family average: 4.34. Strongest topic: `bf_status_consumption_prestige_pricing` (5.79).**


### Ownership and Wealth

| Topic ID | Cluster | Core Question / Text | Evergreen? | Visual Pot. | Sat. Risk | Factual Risk | **Engine Score** |
|---|---|---|---|---|---|---|---|
| `ow_asset_scarcity_and_long_term_value` | asset_scarcity | How true scarcity protects long-term value | Evergreen | 7 | 4 | Medium | **4.9** |
| `ow_provenance_as_a_value_driver` | provenance | Provenance as a real, measurable value driver | Evergreen | 7 | 4 | Medium | **4.54** |
| `ow_real_estate_as_a_status_and_wealth_asset` | real_estate | A property as both status symbol and real asset | Evergreen | 7 | 5 | Medium | **4.43** |
| `ow_collectible_portfolios_as_wealth` | asset_accumulation | Building real wealth via a collectible portfolio | Evergreen | 6 | 5 | Medium | **3.48** |
| `ow_heirloom_assets_generational_wealth` | asset_accumulation | Heirloom assets and generational wealth transfer | Evergreen | 6 | 4 | Medium | **3.68** |
| `ow_fractional_ownership_of_luxury_assets` | asset_accumulation | Fractional ownership of a jet/yacht/property | Evergreen | 6 | 4 | Medium | **3.76** |
| `ow_brand_equity_as_an_owned_asset` | asset_scarcity | A brand's own equity as a real, ownable asset | Evergreen | 6 | 5 | Medium | **3.23** |
| `ow_resale_rights_and_royalties_art` | ip_asset | Resale royalty rights for artists, real economics | Evergreen | 5 | 5 | Medium | **3.02** |
| `ow_control_vs_display_ownership` | ownership_income | Owning to control vs owning to display | Evergreen | 6 | 5 | Medium | **3.27** |
| `ow_luxury_asset_backed_lending` | asset_accumulation | Borrowing against a luxury asset, real economics | Evergreen | 6 | 5 | Medium | **3.29** |

**Family average: 3.76. Strongest topic: `ow_asset_scarcity_and_long_term_value` (4.9).**


## Cross-Channel Findings

**Strongest topic per channel x family (all 18 cells):**

| Channel | Family | Strongest Topic | Score |
|---|---|---|---|
| Finance | Calculation | `calc_mortgage_15_vs_30_total_interest` | 6.66 |
| Finance | Decision Comparison | `dc_rent_vs_buy_breakeven` | 7.1 |
| Finance | System Explanation | `se_how_banks_make_money` | 5.95 |
| Finance | Risk and Protection | `rp_sequence_of_returns_risk` | 6.03 |
| Finance | Behavioral Systems | `bf_lifestyle_inflation_after_raises` | 5.45 |
| Finance | Ownership and Wealth | `ow_cash_flow_vs_net_worth` | 4.61 |
| Tech | Calculation | `calc_gpu_throughput_over_training_run` | 6.9 |
| Tech | Decision Comparison | `dc_local_ai_vs_saas_cost` | 7.11 |
| Tech | System Explanation | `se_how_ai_agents_complete_a_task` | 6.15 |
| Tech | Risk and Protection | `rp_data_privacy_exposure_map` | 4.93 |
| Tech | Behavioral Systems | `bf_tool_chasing_novelty_bias` | 5.22 |
| Tech | Ownership and Wealth | `ow_platform_ownership_economics` | 4.65 |
| Luxury | Calculation | `calc_true_cost_per_wear_designer_bag` | 6.84 |
| Luxury | Decision Comparison | `dc_lease_vs_own_luxury_car` | 7.08 |
| Luxury | System Explanation | `se_how_scarcity_creates_luxury_value` | 6.13 |
| Luxury | Risk and Protection | `rp_authenticity_risk_luxury_resale` | 5.02 |
| Luxury | Behavioral Systems | `bf_status_consumption_prestige_pricing` | 5.79 |
| Luxury | Ownership and Wealth | `ow_asset_scarcity_and_long_term_value` | 4.9 |

**Family averages across all 3 channels:**

| Family | Finance avg | Tech avg | Luxury avg | Overall avg |
|---|---|---|---|---|
| Calculation | 5.90 | 5.66 | 5.46 | **5.68** |
| Decision Comparison | 5.41 | 4.93 | 4.92 | **5.09** |
| System Explanation | 4.71 | 4.67 | 4.62 | **4.67** |
| Risk and Protection | 4.53 | 4.29 | 4.16 | **4.32** |
| Behavioral Systems | 4.51 | 4.14 | 4.34 | **4.33** |
| Ownership and Wealth | 3.76 | 3.65 | 3.76 | **3.72** |

## Automation Suitability and Production Notes

**Appropriate for automation** (well-defined numeric inputs, low assumption ambiguity): every Calculation and Decision Comparison topic across all 3 channels -- all reduce to a claimed-vs-computed check the same way the two validated Finance pilots do.

**Requires human research** (citation-quality sourcing not yet in the pipeline): every Behavioral Systems topic across all 3 channels, plus jurisdiction/tax-specific System Explanation and Ownership and Wealth topics (`se_how_taxes_flow_through_a_business`, `ow_resale_rights_and_royalties_art`, and similar).

**Production cost:** comparable across all 18 channel x family cells -- proof-family/channel choice does not change unit economics; the compositor/render pipeline dominates cost identically regardless of family or channel, consistent with `FINANCE_FORMAT_COMPARISON.md`'s original finding.
