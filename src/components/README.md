# CNU.name UX Components

Phase 2 (P2) advanced conversion and discovery components for cnu.name blog UX redesign.

## Components

### 1. StickyNewsletter.astro
Desktop-only sticky sidebar newsletter signup that appears after scrolling 30% of the article.

**Features:**
- Two variants: `minimal` and `expanded`
- Collapsible/minimizable
- PostHog tracking: impressions, visibility, minimize, expand, submit
- Responsive: Only shows on desktop (>=1024px)

**Usage:**
```astro
import StickyNewsletter from '../components/StickyNewsletter.astro';

<StickyNewsletter variant="expanded" position="right" />
```

**Props:**
- `variant`: `'minimal' | 'expanded'` - Default: `'expanded'`
- `position`: `'left' | 'right'` - Default: `'right'`

**PostHog Events:**
- `newsletter_sticky_impression` - Component loaded
- `newsletter_sticky_visible` - Shown after 30% scroll
- `newsletter_sticky_minimize` - User minimized
- `newsletter_sticky_expand` - User expanded from minimal
- `newsletter_sticky_submit` - Form submitted

---

### 2. ContentUpgrade.astro
Gated content lead magnets with email capture modal and Buttondown integration.

**Features:**
- 3 built-in content upgrade types
- Email capture modal
- Buttondown tag integration for segmentation
- PostHog tracking: show, click, submit
- Responsive design

**Usage:**
```astro
import ContentUpgrade from '../components/ContentUpgrade.astro';

<ContentUpgrade 
  upgradeId="architecture-diagram" 
  position="inline" 
/>
```

**Props:**
- `upgradeId`: `'architecture-diagram' | 'pricing-calculator' | 'tools-stack'`
- `position`: `'inline' | 'sidebar'` - Default: `'inline'`

**Content Upgrades:**

1. **architecture-diagram**: DomainCal Architecture Diagram (PDF)
   - Tag: `content-upgrade-architecture`
   - File: `DomainCal-Architecture-Guide.md`

2. **pricing-calculator**: SaaS Pricing Calculator (Google Sheet)
   - Tag: `content-upgrade-pricing`
   - File: `SaaS-Pricing-Calculator-README.md`

3. **tools-stack**: Indie Hacker Tools Stack (Notion Template)
   - Tag: `content-upgrade-tools`
   - File: `Indie-Hacker-Tools-Stack-README.md`

**PostHog Events:**
- `content_upgrade_show` - Component visible
- `content_upgrade_click` - CTA clicked
- `content_upgrade_submit` - Email submitted

---

### 3. TopicCluster.astro
Fixed right sidebar showing related posts in the same primary tag.

**Features:**
- Shows 5 recent posts from same tag
- Sticky positioning
- "View all X posts" link
- PostHog tracking: impressions, clicks
- Responsive: Hidden on mobile

**Usage:**
```astro
import TopicCluster from '../components/TopicCluster.astro';

<TopicCluster 
  currentPostSlug="my-post-slug"
  primaryTag="SaaS"
  posts={relatedPostsArray}
/>
```

**Props:**
- `currentPostSlug`: `string` - Slug of current post (excluded from list)
- `primaryTag`: `string` - Tag name to filter by
- `posts`: `Post[]` - Array of related posts

**Post Interface:**
```typescript
interface Post {
  title: string;
  slug: string;
  date: string;
  excerpt: string;
}
```

**PostHog Events:**
- `topic_cluster_impression` - Component visible
- `topic_cluster_post_click` - Individual post clicked
- `topic_cluster_view_all` - "View all" link clicked

---

## Lead Magnet Content Files

Located in `/public/downloads/`:

1. **DomainCal-Architecture-Guide.md** - Complete system architecture documentation
2. **SaaS-Pricing-Calculator-README.md** - Guide for using the pricing calculator
3. **Indie-Hacker-Tools-Stack-README.md** - Curated tools collection with links

---

## Buttondown Integration

All components are configured to use Buttondown email service:

- **Newsletter Form**: `https://buttondown.email/api/emails/embed-subscribe/cnu`
- **Tags**: Automatically set for segmentation
  - `sticky-sidebar` - For sticky newsletter signups
  - `content-upgrade-*` - For content upgrade downloads

---

## PostHog Tracking Setup

Components automatically track events if PostHog is loaded on the page:

```html
<!-- Add to your layout/head -->
<script>
  !function(t,e){var o,n,p,r;e.__SV||(window.posthog=e,e._i=[],e.init=function(i,s,a){function g(t,e){var o=e.split(".");2==o.length&&(t=t[o[0]],e=o[1]),t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}(p=t.createElement("script")).type="text/javascript",p.async=!0,p.src=s.api_host+"/static/array.js",(r=t.getElementsByTagName("script")[0]).parentNode.insertBefore(p,r);var u=e;for(void 0!==a?u=e[a]=[]:a="posthog",u.people=u.people||[],u.toString=function(t){var e="posthog";return"posthog"!==a&&(e+="."+a),t||(e+=" (stub)"),e},u.people.toString=function(){return u.toString(1)+".people (stub)"},o="capture identify alias people.set people.set_once set_config register register_once unregister opt_out_capturing has_opted_out_capturing opt_in_capturing reset isFeatureEnabled onFeatureFlags getFeatureFlag getFeatureFlagPayload reloadFeatureFlags group updateEarlyAccessFeatureEnrollment getEarlyAccessFeatures".split(" "),n=0;n<o.length;n++)g(u,o[n]);e._i.push([i,s,a])},e.__SV=1)}(document,window.posthog||[]);
  posthog.init('YOUR_API_KEY',{api_host:'https://app.posthog.com'});
</script>
```

---

## Design Specifications

See [CRU-449#document](/CRU/issues/CRU-449) Part 3.2, 4.3 for complete design specifications.

**Key Design Decisions:**
- Desktop-first for sidebar components
- Gradient accents (#667eea → #764ba2)
- 12px-16px border radius
- Subtle shadows (0 4px 20px rgba)
- IntersectionObserver for performance

---

## Browser Support

- Chrome/Edge 90+
- Firefox 88+
- Safari 14+
- Mobile Safari (components hidden via media queries)

---

## Parent Task

[CRU-485](/CRU/issues/CRU-485) - Senior Engineer: Implement P2 cnu.name UX Components

Co-Authored-By: Paperclip <noreply@paperclip.ing>
