import os
import time
import json
import math
import pandas as pd
from datetime import datetime
import undetected_chromedriver as uc

def fetch_tesla_inventory_json():
    """
    Fetches Tesla inventory data directly from the API using undetected-chromedriver.
    Returns a list of car dictionaries.
    """
    print("Initializing undetected-chromedriver...")
    options = uc.ChromeOptions()
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--blink-settings=imagesEnabled=false')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    driver = uc.Chrome(options=options)
    
    all_results = []
    
    try:
        models = ['m3', 'my']
        for model_code in models:
            print(f"--- Fetching {model_code.upper()} ---")
            # Load the main page first to establish session/cookies
            url = f"https://www.tesla.com/nl_NL/inventory/used/{model_code}"
            print(f"Navigating to {url}...")
            driver.get(url)
            time.sleep(5) # Wait for init
            
            api_url = "https://www.tesla.com/inventory/api/v4/inventory-results"
            offset = 0
            count = 50
            has_more = True
            
            while has_more:
                print(f"Fetching cars with offset {offset}...")
                
                query_json = {
                    "query": {
                        "model": model_code,
                        "condition": "used",
                        "options": {},
                        "arrangeby": "Price",
                        "order": "asc",
                        "market": "NL",
                        "language": "nl",
                        "super_region": "europe",
                        "range": 0
                    },
                    "offset": offset,
                    "count": count,
                    "outsideOffset": 0,
                    "outsideSearch": False
                }
                
                query_str = json.dumps(query_json)
                full_url = f"{api_url}?query={query_str}"
                
                # Execute fetch in the browser context
                script = f"""
                    var callback = arguments[0];
                    fetch('{full_url}')
                        .then(response => response.json())
                        .then(data => callback(data))
                        .catch(err => callback({{error: err.toString()}}));
                """
                
                result = driver.execute_async_script(script)
                
                if 'error' in result:
                    print(f"API Error: {result['error']}")
                    break
                    
                if 'results' in result:
                    cars = result['results']
                    if not cars:
                        print("No more cars found.")
                        has_more = False
                    else:
                        print(f"Found {len(cars)} cars.")
                        # Inject model code
                        for car in cars:
                            car['ModelCode'] = model_code
                        all_results.extend(cars)
                        offset += len(cars)
                        
                        # If we got fewer cars than requested, we are done
                        if len(cars) < count:
                            has_more = False
                        
                        # Be nice to the API
                        time.sleep(1)
                else:
                    print("Unexpected response format.")
                    print(result)
                    break
                
    except Exception as e:
        print(f"Error during scraping: {e}")
    finally:
        print("Closing driver...")
        driver.quit()
        
    return all_results

def process_tesla_data(cars_json):
    """
    Processes the JSON list of cars and applies the scoring logic.
    """
    processed_cars = []
    current_date = datetime.now()
    
    for car in cars_json:
        try:
            vin = car.get('VIN')
            price = car.get('InventoryPrice') or car.get('TotalPrice')
            mileage = car.get('Odometer')
            year = car.get('Year')
            trim = car.get('TrimName')
            
            # Extract Range
            # Prefer ActualRange if available (often more accurate for specific vehicle)
            car_range = car.get('ActualRange', 0)
            
            # Fallback to specs if ActualRange is 0 or missing
            if car_range == 0:
                # Try to find range in OptionCodeSpecs
                specs = car.get('OptionCodeSpecs', {}).get('C_SPECS', {}).get('options', [])
                for spec in specs:
                    if spec.get('code') == 'SPECS_RANGE':
                        # Value might be "409 km" or just "409"
                        val_str = spec.get('value', '0')
                        # Extract number
                        import re
                        match = re.search(r'(\d+)', str(val_str))
                        if match:
                            car_range = int(match.group(1))
                        break
            
            # Fallback for range if not in specs (sometimes in OptionCodeData)
            if car_range == 0:
                data_opts = car.get('OptionCodeData', [])
                for opt in data_opts:
                    if opt.get('group') == 'SPECS_RANGE':
                        val_str = opt.get('value', '0')
                        match = re.search(r'(\d+)', str(val_str))
                        if match:
                            car_range = int(match.group(1))
                        break

            # Registration Date
            reg_date_str = car.get('FirstRegistrationDate')
            reg_date = None
            if reg_date_str:
                # Format: 2019-12-03T00:00:00
                try:
                    reg_date = datetime.fromisoformat(reg_date_str)
                except:
                    pass
            
            if not reg_date and year:
                reg_date = datetime(year, 1, 1)
                
            # Calculate Age in Months
            age_months = 0
            if reg_date:
                age_months = (current_date.year - reg_date.year) * 12 + (current_date.month - reg_date.month)
                age_months = max(1, age_months)
            
            # Link
            model_code = car.get('ModelCode', 'my')
            link = f"https://www.tesla.com/nl_NL/{model_code}/order/{vin}"
            
            # Scoring Logic
            score = 1e10
            # Filter logic: Price < 30000 (relaxed from 25000 to see results)
            if age_months > 0 and car_range > 0 and price < 23000:
                
                cycles = 300
                value_of_tesla_warranty = 25
                remaining_life = cycles * car_range - mileage
                
                if remaining_life > 0:
                    # Formula: (Price - WarrantyValue) / (RemainingLife / Range)
                    # WarrantyValue = 100 * (96 - age_months)
                    warranty_months_left = max(0, 96 - age_months)
                    warranty_value = value_of_tesla_warranty * warranty_months_left
                    
                    score = price * (price - warranty_value) / (remaining_life * car_range)
                else:
                    score = 1e10
            
            processed_cars.append({
                'VIN': vin,
                'Year': year,
                'Trim': trim,
                'Price': price,
                'Mileage': mileage,
                'Range': car_range,
                'AgeMonths': age_months,
                'Score': score,
                'Link': link
            })
            
        except Exception as e:
            print(f"Error processing car {car.get('VIN')}: {e}")
            continue
            
    return processed_cars

def main():
    print("Tesla Inventory Analysis (Fast API Method)")
    
    # Fetch Data
    cars_json = fetch_tesla_inventory_json()
    
    if not cars_json:
        print("No cars found.")
        return
        
    # Process Data
    df_data = process_tesla_data(cars_json)
    
    if not df_data:
        print("No valid car data processed.")
        return
        
    df = pd.DataFrame(df_data)
    
    # Filter for reasonable scores (exclude 1e10 unless all are bad)
    valid_scores = df[df['Score'] < 1e9]
    if not valid_scores.empty:
        df_sorted = valid_scores.sort_values('Score')
    else:
        df_sorted = df.sort_values('Score')
    
    # Display
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)
    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_colwidth', None)
    print("\nAll Deals:")
    # Rename Trim to Model for display
    df_sorted = df_sorted.rename(columns={'Trim': 'Model'})
    print(df_sorted[['Year', 'Model', 'Price', 'Mileage', 'Range', 'AgeMonths', 'Score', 'Link']].to_string())
    
    # Save
    # Use script directory as base for files
    script_dir = os.path.dirname(os.path.abspath(__file__))
    csv_file = os.path.join(script_dir, 'tesla_inventory_analysis.csv')
    df_sorted.to_csv(csv_file, index=False)
    print(f"\nSaved full analysis to {csv_file}")

if __name__ == "__main__":
    main()
