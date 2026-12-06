import pandas as pd
import plotly.express as px
import streamlit as st
from pathlib import Path

st.set_page_config(page_title="Supply Chain Dashbord", layout="wide")



DATA_FILE = Path(__file__).parent /"data"/"DataCoSupplyChainDataset.csv"
#st.write("Looking for:", DATA_FILE)
#st.write("File exists:", DATA_FILE.exists())
@st.cache_data
def load_data():
    data = pd.read_csv(DATA_FILE, encoding="latin-1", parse_dates=["order date (DateOrders)"])
    data["year"] = data["order date (DateOrders)"].dt.year
    data["profit"] = data["Order Profit Per Order"]
    data["Days_late"] = data["Days for shipping (real)"] - data["Days for shipment (scheduled)"] 
    return data

st.title("Supply Chain Dashboard")
with st.expander(" i How the numbers are calculated"):
    st.markdown("""
    **Orders:** each row in the data is one *item*, and one order can have several items.
    So orders are counted as unique 'Order Id's ('nunique'), not rows.
    Late real shipping days are more than scheduled days
    ('Days for shipping (real)'- 'Days for shipment (scheduled)' > 0).
    **Unprofitable:** `Order Profit Per Order` is below 0.

    **Late & unprofitable:** an order that is late **and** has at least one item with negative profit.

    **Total loss:** the sum of the negative profit of those items.


    """)
data = load_data()
#st.dataframe(data.head())
data = data.drop_duplicates()
data = data.drop(columns=["Customer Email", "Customer Password"])
data = data[data["Delivery Status"] != "Shipping canceled"]

def filter_data(region, shipping_mode):
    mask = pd.Series(True, index=data.index)
    if region:
        mask &= data["Order Region"].isin(region)
    if shipping_mode:
        mask &= data["Shipping Mode"].isin(shipping_mode)
    return data.loc[mask].copy()
       # data["Order Region"].isin(region)
       # & data["Shipping Mode"].isin(shipping_mode)
        
    #].copy()

    
regions = st.sidebar.multiselect("Region", sorted(data["Order Region"].unique()))
modes = st.sidebar.multiselect("Shipping mode", sorted(data["Shipping Mode"].unique()))

view = filter_data(regions, modes)
#st.write("Orders after filter:", len(view))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total_orders", f"{view['Order Id'].nunique():,}")

late_loss = view[(view["Days_late"]> 0) & (view["profit"]< 0)]
total_loss = late_loss["profit"].sum()
orders = view["Order Id"].nunique()
share = late_loss["Order Id"].nunique() /orders * 100 if orders else 0

c2.metric("Late & unprofitable orders", f"{late_loss['Order Id'].nunique():,}")
c3.metric("Total loss", f"${total_loss:,.2f}")
#st.write("Late & unprofitable orders", late_loss["Order Id"].nunique())
#st.write("Total loss on those orders", round(total_loss, 2))
c4.metric("% late & unprofitable", f"{share:.1f}%")

st.download_button("Download late & unprofitable orders (CSV)",
                   late_loss.to_csv(index=False), "late_unprofitable.csv")



by_region = (
    late_loss.groupby("Order Region")
    .agg(orders=("Order Id", "nunique"), loss=("profit", "sum"))
    .sort_values("loss")
    .reset_index()
)
#st.subheader("Late & unprofitable: loss by region")
st.dataframe(by_region)
if not late_loss.empty:
   # st.info("No late & unprofitable orders for this filter")
#else:
    fig = px.bar(by_region, x="loss", y="Order Region", orientation="h",
             title="Total loss on late & unprofitable orders by region")
 #   st.plotly_chart(fig)




by_mode = (late_loss.groupby("Shipping Mode")
           .agg(orders=("Order Id", "nunique"), loss=("profit", "sum"))
           .sort_values("loss").reset_index())

by_category = (late_loss.groupby("Category Name")
               .agg(orders=("Order Id", "nunique"), loss=("profit", "sum"))
               .sort_values("loss").reset_index())

profit_by_cat = view.groupby("Category Name")["profit"].sum()
by_category["total_profit"] = by_category["Category Name"].map(profit_by_cat)

by_category["loss_%_of_profit"] =(-by_category["loss"] / by_category["total_profit"] * 100).round(1)

#st.subheader("Loss compared with profit, by category")
#st.dataframe(by_category.head(10))

by_combo = (late_loss.groupby(["Order Region", "Shipping Mode"])
            .agg(orders=("Order Id", "nunique"), loss=("profit", "sum"))
            .sort_values("loss").reset_index())

#st.subheader("Top 10 problems to tackle first")
#st.dataframe(by_combo.head(10))

fig2 = px.bar(by_category.head(10), x="loss", y = "Category Name", orientation ="h",
              title="Top 10 categories by loss (late & unprofitable)")
#st.plotly_chart(fig2)

fig3 = px.bar(by_mode, x="loss", y="Shipping Mode", orientation="h",
              title="Loss by shipping mode (late & unprofitable)")
#st.plotly_chart(fig3)

#st.dataframe(by_mode)
#st.dataframe(by_category.head(5))

#st.subheader("Copy these")
#st.code(by_mode.to_string())
#st.code(by_category.head(5).to_string())

#st.subheader("Promised vs actual shipping days by mode")

mode_check = (
    view.groupby("Shipping Mode")
    .agg(
        orders=("Order Id", "nunique"),
        promised_days=("Days for shipment (scheduled)", "mean"),
        actual_days= ("Days for shipping (real)", "mean")
    )
    .reset_index()
)


late_orders = view[view["Days_late"] >0].groupby("Shipping Mode")["Order Id"].nunique()
mode_check["late_orders"] = mode_check["Shipping Mode"].map(late_orders).fillna(0)
mode_check["late_%"] = (mode_check["late_orders"] / mode_check["orders"] *100).round(1)

#st.dataframe(mode_check)

late_by_type = view.groupby("Type").agg(
    orders=("Order Id", "nunique"),
    promised_days=("Days for shipment (scheduled)", "mean"),
    actual_days=("Days for shipping (real)", "mean"),
)

#st.dataframe(late_by_type)

tab1, tab2, tab3 = st.tabs(["Where we lose money", "Shipping modes", "Categories"])
with tab1:
    # region chart + top 10 problems
    st.subheader("Late & unprofitable: loss by region")
    if late_loss.empty:
        st.info("!No late & unprofitable orders for this filter")
    else:
        st.plotly_chart(fig)
    st.subheader("Top 10 problems to tackle first")
    st.dataframe(by_combo.head(10))
    
with tab2:
    # mode chart + promnised vs actual table
    st.plotly_chart(fig3)
    st.subheader("Promised vs actual shipping days by mode")
    st.dataframe(mode_check)

with tab3:
    # category chart + loss vs profit table
    st.plotly_chart(fig2)
    st.dataframe(by_category.head(10))
