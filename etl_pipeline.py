import pandas as pd
import requests
from datetime import datetime
from email_sender import send_email

# ==========================================
# 1. Extract (fetch data from API)
# ==========================================
def fetch_data(url):
    try:
        print(f"Connecting: {url} ...")
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"Success, {len(data)} orders were retrieved!")
            return data
        else:
            print(f"Error: {response.status_code}")
            return []
    except Exception as e:
        print(f"Failed! Please check: {e}")
        return []

# ===============================
# 2. Transform (Cleaning data)
# ===============================
def process_data(data_a, data_b):
    df_list = []

    # --- Platform A ---
    if data_a:
        df_a = pd.DataFrame(data_a)
        # rename columns
        df_a = df_a.rename(columns={
            "order_id": "Order_ID",
            "purchase_time": "Time",
            "show_name": "Show",          
            "total_price": "Revenue",   
            "discount_type": "Discount",
            "customer_mobile": "Phone"
        })
        df_a = df_a[["Order_ID", "Time", "Show", "Revenue", "Discount"]]
        df_a["Source"] = "Platform_A"
        df_list.append(df_a)

    # --- Platform B ---
    if data_b:
        df_b = pd.DataFrame(data_b)
    
        df_b = df_b.rename(columns={
            "trans_id": "Order_ID",       
            "created_at": "Time",
            "event": "Show",              
            "pay_final": "Revenue",      
            "promo": "Discount"           
        })
        
        # Handling differences in time formats
        df_b["Time"] = pd.to_datetime(df_b["Time"])
        
        df_b = df_b[["Order_ID", "Time", "Show", "Revenue", "Discount"]]
        df_b["Source"] = "Platform_B"
        df_list.append(df_b)

    # merge data
    if df_list:
        final_df = pd.concat(df_list, ignore_index=True)
        final_df["Time"] = pd.to_datetime(final_df["Time"])
        return final_df
    else:
        return pd.DataFrame()
def fetch_yesterday_baseline():
    """Retrieve yesterday's summary data from the API"""
    url = "http://127.0.0.1:5001/api/history/yesterday_total"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.json() # {'total_revenue': 123, 'total_orders': 50}
    except:
        pass
    return None 

# ====================
# 3. Load & Analyze 
# ====================
def generate_report(df, baseline_data):
    if df.empty:
        print("No data available.")
        return

    # today's data
    today_revenue = df["Revenue"].sum()
    today_orders = len(df)
    
    # yesterday's data 
    if baseline_data:
        yest_revenue = baseline_data['total_revenue']
        yest_orders = baseline_data['total_orders']
        
        # growth rate
        rev_diff_pct = ((today_revenue - yest_revenue) / yest_revenue) * 100 if yest_revenue else 0
        order_diff = today_orders - yest_orders
        
    
    else:
        # if no yesterday's data
        yest_revenue = 0
        yest_orders = 0
        rev_diff_pct = 0
        order_diff = 0
  

    # print 
    lines = []
    lines.append("="*40)
    lines.append(f"Daily Sales Report ({datetime.now().strftime('%Y-%m-%d')})")
    lines.append("="*40)
    lines.append("1. Performance Vs. Yesterday (Data from API):")
    lines.append(f"Revenue:    ${today_revenue:,.2f}  (Prev: ${yest_revenue:,.2f} | {rev_diff_pct:+.2f}%)")
    lines.append(f"Orders:     {today_orders}          (Prev: {yest_orders}       | {order_diff:+d})")
    lines.append("-"*30)
    lines.append("2. Breakdown by Show:")
    lines.append(df.groupby("Show")["Revenue"].sum().sort_values(ascending=False).to_string())


    report_text = "\n".join(lines)
    print(report_text)
    return report_text



if __name__ == "__main__":
    # 1. today's data
    url_a = "http://127.0.0.1:5001/api/platform_a/orders"
    url_b = "http://127.0.0.1:5001/api/platform_b/sales"
    
    raw_a = fetch_data(url_a)
    raw_b = fetch_data(url_b)
    
    # 2. yesterday's data
    print(" Fetching historical baseline from Server...")
    yesterday_data = fetch_yesterday_baseline()
    
    # 3. report
    clean_df = process_data(raw_a, raw_b)
    generate_report(clean_df, yesterday_data)
    report_text = generate_report(clean_df, yesterday_data)

    # 4.send email
    if report_text:   # Prevent sending empty emails when there is no data.
        send_email(
            subject=f"Daily Sales Report - {datetime.now().strftime('%Y-%m-%d')}",
            body=report_text
        )
        print("Email sent!")
    else:
        print("No report generated, email not sent.")
        