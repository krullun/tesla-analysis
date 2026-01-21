# Tesla Inventory Analysis

This project scrapes the Tesla inventory website (specifically for the Netherlands market) to find Model 3 and Model Y vehicles. It scores and ranks them based on price, mileage, and range.

## Prerequisites

- Python 3.x
- Google Chrome browser installed
- [Pip](https://pip.pypa.io/en/stable/)

## Installation

1. Clone or download this repository.
2. Install the required Python packages:

   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the analysis script:

```bash
python3 tesla_analysis.py
```

The script will:
1. Launch an automated Chrome browser instance.
2. Fetch inventory data for Used Model 3 and Model Y in the NL region.
3. Calculate a "value score" for each car.
4. Print the top deals to the console.
5. Save the full results to `tesla_inventory_analysis.csv`.

## Disclaimer

This tool uses `undetected-chromedriver` to access the Tesla inventory. It is for educational and personal use purposes.
