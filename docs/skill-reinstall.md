# Claude Code Skills 重裝指令

電腦重灌後，在 PowerShell 逐一執行以下指令。
每次出現範圍選項選 **Global**。

## 安裝指令

```powershell
# 1. marketingskills（60+ 行銷子 skills）
npx skills add coreyhaines31/marketingskills --agent claude-code

# 2. brand-building-skills（品牌相關 skills）
npx skills add arnabbagxd/Brand-building-skills --agent claude-code

# 3. garden-skills（包含 web-design-engineer 等設計 skills）
npx skills add ConardLi/garden-skills --agent claude-code

# 4. frontend-design toolkit
npx skills add wilwaldon/Claude-Code-Frontend-Design-Toolkit --agent claude-code

# 5. ui-ux-pro-max
npx skills add nextlevelbuilder/ui-ux-pro-max-skill --skill ui-ux-pro-max --agent claude-code

# 6. headroom
npx skills add headroomlabs-ai/headroom --agent claude-code

# 7. planning-with-files（含多語言版）
npx skills add OthmanAdi/planning-with-files --agent claude-code

# 8. task-observer
npx skills add rebelytics/one-skill-to-rule-them-all --skill task-observer --agent claude-code
```

## 安裝後確認

```powershell
Get-ChildItem "$env:USERPROFILE\.claude\skills\" | Select-Object Name
```

## 預期安裝的 skills 清單

| 來源 | 包含的 skills |
|------|--------------|
| marketingskills | ab-testing, ad-creative, ads, ai-seo, analytics, aso, attribution, b2b-brand-marketing, churn-prevention, co-marketing, cold-email, community-marketing, competitor-profiling, competitors, content-strategy, conversion-tracking, cro, customer-research, d2c-marketing, directory-submissions, email-marketing, emails, events, find-skills, free-tools, google-ads, influencer-marketing, launch, lead-magnets, link-building, marketing-council, marketing-ideas, marketing-loops, marketing-plan, marketing-psychology, meta-ads, offers, onboarding, paywalls, personal-brand, popups, pricing, product-marketing, programmatic-seo, prospecting, public-relations, rebranding, referrals, reverse-engineer-marketing, revops, sales-enablement, schema, seo-audit, signup, site-architecture, sms, social, target-audience, ugc-strategy, video, whatsapp-marketing |
| brand-building-skills | brand-architecture, brand-audit, brand-context, brand-guidelines, brand-identity, brand-launch, brand-manifesto, brand-measurement, brand-messaging, brand-naming, brand-packaging, brand-partnerships, brand-positioning, brand-story, brand-strategy, brand-voice, competitor-branding |
| garden-skills | web-design-engineer, beautiful-article, copywriting, copy-editing, motion-showreel, web-video-presentation |
| frontend-design toolkit | figure-studio, gpt-image-2, image, kb-retriever |
| ui-ux-pro-max | ui-ux-pro-max |
| headroom | headroom |
| planning-with-files | planning-with-files, planning-with-files-ar, planning-with-files-de, planning-with-files-es, planning-with-files-zh, planning-with-files-zht |
| task-observer | task-observer |

## 注意事項

- 安裝時務必選 **Global** 範圍，否則只對當前專案有效
- 雲端 session 看不到本機 skills，重啟後才會同步
- `theme-factory` 是 Claude Code 內建 skill，不需安裝
