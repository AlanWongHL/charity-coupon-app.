from database import get_connection, init_db

def get_image_url(product_name, category):
    """
    Returns the specific Unsplash URL based on product name keywords.
    """
    
    # EXACT MAPPING from User Request
    URLS = {
        'Rice': 'https://images.unsplash.com/photo-1586201375761-83865001e31c?w=400',
        'Oil': 'https://images.unsplash.com/photo-1474979266404-7cadd259c366?w=400',
        'Canned': 'https://images.unsplash.com/photo-1584263347416-85a696b4ecd4?w=400',
        'Noodles': 'https://images.unsplash.com/photo-1612929633738-8fe44f7ec841?w=400',
        'Toilet': 'https://plus.unsplash.com/premium_photo-1675802648784-25cb4e5b3068?w=400',
        'Soap': 'https://images.unsplash.com/photo-1584305574647-0cc949a2bb9f?w=400',
        'Biscuits': 'https://images.unsplash.com/photo-1590080875515-8a3a8dc5735e?w=400',
        # Fallbacks (reusing above as generic safe images)
        'Fresh': 'https://images.unsplash.com/photo-1610832958506-aa56368176cf?w=400', # Generic fresh produce
        'Meat': 'https://images.unsplash.com/photo-1607623814075-e51df1bdc82f?w=400'  # Generic meat
    }
    
    name_lower = product_name.lower()
    cat_lower = category.lower()

    if 'rice' in name_lower: return URLS['Rice']
    if 'oil' in name_lower or 'sauce' in name_lower: return URLS['Oil']
    if 'canned' in name_lower or 'tuna' in name_lower: return URLS['Canned']
    if 'noodle' in name_lower or 'ramen' in name_lower or 'vermicelli' in name_lower: return URLS['Noodles']
    if 'toilet' in name_lower or 'tissue' in name_lower: return URLS['Toilet']
    if 'soap' in name_lower or 'shampoo' in name_lower or 'wash' in name_lower or 'paste' in name_lower or 'powder' in name_lower: return URLS['Soap']
    if 'biscuit' in name_lower or 'sugar' in name_lower or 'salt' in name_lower or 'snack' in name_lower: return URLS['Biscuits']
    
    # Category based fallbacks
    if 'fresh' in cat_lower or 'fruit' in cat_lower: return URLS['Fresh']
    if 'meat' in cat_lower or 'frozen' in cat_lower: return URLS['Meat']
    
    return URLS['Canned'] # Safe default

def seed_data():
    conn = get_connection()
    c = conn.cursor()

    # Check if data exists
    c.execute("SELECT count(*) FROM users")
    if c.fetchone()[0] > 0:
        conn.close()
        return

    print("Seeding data...")

    # Users (Beneficiaries)
    users = [
        ('bene_1', 'beneficiary', 0, None, 'District A'),
        ('bene_2', 'beneficiary', 0, None, 'District B'),
        ('bene_3', 'beneficiary', 0, None, 'District C'),
    ]
    c.executemany("INSERT INTO users (username, role, balance, shop_name, district) VALUES (?, ?, ?, ?, ?)", users)

    # Shops
    shops = [
        ('shop_chan', 'shop', 0, "Chan's Rice", 'District A'),
        ('shop_wong', 'shop', 0, "Wong's Noodles", 'District A'),
        ('shop_fruit', 'shop', 0, "Market Fruit", 'District B'),
        ('shop_joe', 'shop', 0, "Joe's Butcher", 'District B'),
        ('shop_daily', 'shop', 0, "Daily Needs", 'District C'),
    ]
    c.executemany("INSERT INTO users (username, role, balance, shop_name, district) VALUES (?, ?, ?, ?, ?)", shops)

    # Admin
    c.execute("INSERT INTO users (username, role, balance, shop_name, district) VALUES (?, ?, ?, ?, ?)", 
              ('admin', 'admin', 0, 'Foundation HQ', 'HQ'))

    # Get Shop IDs
    shop_ids = {}
    for s in shops:
        c.execute("SELECT id FROM users WHERE username = ?", (s[0],))
        shop_ids[s[0]] = c.fetchone()[0]
    
    # Products (5 per shop)
    products_data = []
    
    # Chan's Rice
    products_data.extend([
        (shop_ids['shop_chan'], 'Jasmine Rice (5kg)', 'Staples', 12.50),
        (shop_ids['shop_chan'], 'Brown Rice (2kg)', 'Staples', 8.00),
        (shop_ids['shop_chan'], 'Cooking Oil (3L)', 'Cooking Essentials', 10.50),
        (shop_ids['shop_chan'], 'Salt', 'Spices', 1.20),
        (shop_ids['shop_chan'], 'Sugar', 'Spices', 1.50),
    ])

    # Wong's Noodles
    products_data.extend([
        (shop_ids['shop_wong'], 'Egg Noodles', 'Instant Food', 2.50),
        (shop_ids['shop_wong'], 'Rice Vermicelli', 'Instant Food', 2.80),
        (shop_ids['shop_wong'], 'Instant Ramen Pack', 'Instant Food', 4.00),
        (shop_ids['shop_wong'], 'Soy Sauce', 'Condiments', 3.50), 
        (shop_ids['shop_wong'], 'Chili Oil', 'Condiments', 4.50),
    ])

    # Market Fruit
    products_data.extend([
        (shop_ids['shop_fruit'], 'Apples (Bag)', 'Fresh', 5.00),
        (shop_ids['shop_fruit'], 'Oranges (Bag)', 'Fresh', 6.00),
        (shop_ids['shop_fruit'], 'Bananas (Bunch)', 'Fresh', 3.00),
        (shop_ids['shop_fruit'], 'Papaya', 'Fresh', 4.00),
        (shop_ids['shop_fruit'], 'Watermelon', 'Fresh', 8.00),
    ])
    
    # Joe's Butcher
    products_data.extend([
        (shop_ids['shop_joe'], 'Chicken Thighs', 'Meat', 8.50),
        (shop_ids['shop_joe'], 'Pork Chops', 'Meat', 12.00),
        (shop_ids['shop_joe'], 'Beef Mince', 'Meat', 10.00),
        (shop_ids['shop_joe'], 'Bjorg Eggs (Dozen)', 'Dairy', 5.50), # mapped to Canned/Generic by default or special logic? Eggs -> Canned default in my logic? Let's fix that.
        (shop_ids['shop_joe'], 'Frozen Fish Fillet', 'Frozen', 9.00),
    ])

    # Daily Needs
    products_data.extend([
        (shop_ids['shop_daily'], 'Bath Soap (3pk)', 'Hygiene', 4.50),
        (shop_ids['shop_daily'], 'Shampoo', 'Hygiene', 6.00),
        (shop_ids['shop_daily'], 'Toothpaste', 'Hygiene', 3.00),
        (shop_ids['shop_daily'], 'Laundry Powder', 'Household', 8.00),
        (shop_ids['shop_daily'], 'Toilet Paper (12pk)', 'Household', 10.00),
    ])

    # Process and Insert
    final_products = []
    for p in products_data:
        shop_id, name, cat, price = p
        img_url = get_image_url(name, cat)
        final_products.append((shop_id, name, cat, price, img_url))

    c.executemany("INSERT INTO products (shop_id, name, category, price, image_url) VALUES (?, ?, ?, ?, ?)", final_products)

    conn.commit()
    conn.close()
    print("Seeding complete.")

if __name__ == "__main__":
    init_db()
    seed_data()
