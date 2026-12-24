---
# Read by check.py and blogger.py. Edit here; the prose below is for the writer.

blog_name: Lickles Snack Notes

# Products a post may link to. A post links with [text](product:KEY).
# Fill in url from Lickles' own public listings (their site, Blinkit, Zepto,
# Amazon). Leave it empty until Lickles confirms it: check.py fails any post
# that links to a product with no url, so nothing goes out with a guessed link.
# Confirm each name against the pack before the first post goes live.
products:
  makhana:
    name: Lickles Roasted Makhana
    url: ""
  rice-chips:
    name: Lickles Brown Rice Chips
    url: ""

# Other outside links a post may use, as full https URLs. Keep it short:
# Lickles' own pages only. Anything else fails check.py.
allowed_links: []

# Words and claims a post must never use (case does not matter). FSSAI's
# advertising and claims rules limit health and nutrition claims, and the
# client has not given us label facts, so posts make none.
banned:
  - weight loss
  - lose weight
  - fat loss
  - fat burning
  - burn fat
  - slimming
  - diabetic
  - diabetes
  - blood sugar
  - cholesterol
  - heart healthy
  - heart-healthy
  - cure
  - cures
  - heals
  - detox
  - immunity
  - immune
  - superfood
  - guilt-free
  - guilt free
  - healthiest
  - 100% healthy
  - doctor recommended
  - clinically
  - proven
  - high protein
  - high-protein
  - protein-rich
  - protein rich
  - low calorie
  - low-calorie
  - zero calorie
  - low fat
  - low-fat
  - fat-free
  - fat free
  - gluten-free
  - gluten free
  - sugar-free
  - sugar free
  - keto
  - vegan
  - organic
  - no preservatives
  - preservative-free
  - best in india
  - number one
  - "#1"
  - cheapest
  - discount
  - special offer
  - lowest price

# Nutrition words. check.py fails "12 g protein", "5 grams of sugar",
# "protein: 12 g", any number with kcal or calories, and any percent sign.
# Recipe amounts such as "2 tablespoons sugar" or "100 g makhana" still pass.
nutrition_words:
  - protein
  - fibre
  - fiber
  - fat
  - fats
  - carb
  - carbs
  - carbohydrate
  - carbohydrates
  - sugar
  - sugars
  - sodium
  - salt content
  - calorie
  - calories
  - kcal
  - cal
  - cholesterol
  - vitamin
  - iron
  - calcium
  - magnesium
  - potassium
  - nutrient
  - nutrients
---

# Lickles blog: brand and writing guide

This is the guide for whoever writes a post, Claude or a person. `check.py` enforces the parts that can be checked. The rest is judgement.

## Who reads the blog

People in Indian cities searching for a snack idea, a recipe or something for an occasion: a tiffin, an office drawer, a party platter, a fasting day, a movie night. They want a quick answer, then a few ideas they can use today.

## What a post does

1. **Answers the search in the first paragraph.** 25 to 70 words, with the target phrase in it. AI answers (Google AI Overview, ChatGPT, Perplexity) quote this paragraph, so it has to make sense on its own.
2. **Gives real, useful ideas.** Recipes with steps, combinations, packing tips, serving tips. Something a reader would save.
3. **Mentions a Lickles product where it fits naturally**, once or twice, with a product link. It is not an advert. If a product does not fit the topic, pick another topic.
4. **Ends with 3 to 5 questions people really ask** (from Google's "People also ask" and autocomplete), each answered in two to four sentences.
5. **Links to one or two earlier posts** with `[text](post:slug)` once there are any.

## Facts we may state

- Generic food facts that are common knowledge and easy to check: makhana is the seed of the fox nut (lotus family) plant and much of it comes from Bihar; rice chips are made from rice; how to roast, season and store a snack.
- Lickles product names, and that they are sold on quick-commerce apps, and the product link.

## Facts we may not state

- **No nutrition figures** of any kind: no grams, calories, percent, "rich in", "source of".
- **No health claims**: nothing about weight, sugar, the heart, digestion, immunity, illness or "healthier than".
- **No claims about how Lickles makes its products** (air-popped, roasted not fried, ingredients, oil) until Lickles confirms them in writing.
- **No prices, offers, ratings, sales figures, customer quotes or reviews.** Never invent a customer, a number or a result.
- **No comparisons with other brands** by name.
- **Do not call a Lickles product healthy, light, nutritious or good for you.** Describe how it tastes and how to use it.

## Voice

- Plain words, short sentences, warm and practical. Indian English: tiffin, kadhai, chaat masala, lakh, not "lunchbox snack hack".
- Second person ("you"), present tense.
- No em dashes. Use a comma, a colon or a new sentence.
- No hype words: amazing, ultimate, game-changer, must-try, delicious overload.
- Headings say what the section gives ("Five tiffin ideas that stay crisp"), not clever wordplay.

## Format

- Title up to 60 characters, with the target phrase in it.
- Meta description 120 to 150 characters (the most Blogger's Search description box takes). Blogger's API cannot set it, so the approver pastes it into **Search description** in the post settings.
- 800 words or more in the body, with H2 (`##`) sections, and the target phrase in at least one H2.
- Lists and short steps rather than long paragraphs.
- No images are added by the script. The approver can add a real Lickles photo in Blogger. Never use stock photos that look like Lickles packs.
