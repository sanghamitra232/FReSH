# FReSH — Food Recommendation based on Sensitivities & Health
### 🍽️ Jalandhar Edition — 52 restaurants, 2,868 dishes

---

## Quick Start

### 1. Install dependencies
```
pip install flask pandas openpyxl
```

### 2. Project structure
```
fresh/
├── app.py              ← Flask backend
├── requirements.txt
├── data/
│   └── master.csv      ← Pre-merged data (all 52 restaurants)
└── frontend/
    └── index.html      ← Full UI
```

### 3. Run the server
```
python app.py
```

### 4. Open browser
```
http://localhost:5000
```

---

## Features
- ✅ Filter by **allergies** (milk, gluten, egg, peanut, tree nuts, soy, sesame, shellfish, fish, onion, garlic, tomato)
- ✅ Filter by **medical diets** (diabetic, low-sodium, low-fat, thyroid-friendly, low-FODMAP, pregnancy-safe, vegan, vegetarian)
- ✅ Filter by **religious preferences** (Jain, Halal, Kosher, Hindu Veg, Sikh, No Beef, No Pork)
- ✅ Custom **dislikes** (type any ingredient)
- ✅ Filter by **specific restaurant**
- ✅ Upload banner **image or video** on the hero section
- ✅ SAFE dishes shown in green, BLOCKED in red with reason

---

## Regenerate master.csv (if you add more xlsx files)
```python
import pandas as pd, os, re
data_dir = 'path/to/AIML dishes data/'
files = [f for f in os.listdir(data_dir) if f.endswith('.xlsx')]
all_dfs = []
for f in files:
    restaurant = re.sub(r'\s*\d+\s*Items.*', '', f.replace('_',' ').replace('.xlsx','')).strip()
    df = pd.read_excel(data_dir + f, usecols=['Category','Dish Name','Ingredients'])
    df['restaurant'] = restaurant
    all_dfs.append(df)
master = pd.concat(all_dfs, ignore_index=True)
master.columns = ['category','dish','ingredients','restaurant']
master.dropna(subset=['ingredients'], inplace=True)
master['ingredients'] = master['ingredients'].str.lower()
master.to_csv('data/master.csv', index=False)
print(f'{len(master)} dishes saved')
```
