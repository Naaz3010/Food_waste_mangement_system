"""
Local Food Wastage Management System
-------------------------------------
A Streamlit application that connects surplus food providers with people/
organizations in need. Backed by a SQLite database (food_wastage.db) built
from providers_data.csv, receivers_data.csv, food_listings_data.csv and
claims_data.csv.

Run with:  streamlit run app.py
"""

import os
import sqlite3
from datetime import date, datetime

import pandas as pd
import streamlit as st
import altair as alt

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Local Food Wastage Management System",
    page_icon="🥗",
    layout="wide",
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "food_wastage.db")

CSV_FILES = {
    "providers": "providers_data.csv",
    "receivers": "receivers_data.csv",
    "food_listings": "food_listings_data.csv",
    "claims": "claims_data.csv",
}


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def build_database_if_needed():
    """Create food_wastage.db from the raw CSVs the first time the app runs,
    or if the database file is missing."""
    if os.path.exists(DB_PATH):
        return

    conn = sqlite3.connect(DB_PATH)
    providers = pd.read_csv(os.path.join(BASE_DIR, CSV_FILES["providers"]))
    receivers = pd.read_csv(os.path.join(BASE_DIR, CSV_FILES["receivers"]))
    food = pd.read_csv(os.path.join(BASE_DIR, CSV_FILES["food_listings"]))
    claims = pd.read_csv(os.path.join(BASE_DIR, CSV_FILES["claims"]))

    food["Expiry_Date"] = pd.to_datetime(food["Expiry_Date"], format="%m/%d/%Y")
    claims["Timestamp"] = pd.to_datetime(claims["Timestamp"], format="%m/%d/%Y %H:%M")

    providers.to_sql("providers", conn, if_exists="replace", index=False)
    receivers.to_sql("receivers", conn, if_exists="replace", index=False)
    food.to_sql("food_listings", conn, if_exists="replace", index=False)
    claims.to_sql("claims", conn, if_exists="replace", index=False)
    conn.commit()
    conn.close()


def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def run_query(query, params=None):
    conn = get_connection()
    try:
        df = pd.read_sql(query, conn, params=params or [])
    finally:
        conn.close()
    return df


def run_write(query, params=None):
    conn = get_connection()
    try:
        conn.execute(query, params or [])
        conn.commit()
    finally:
        conn.close()


build_database_if_needed()


# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------
st.sidebar.title("🥗 Food Wastage System")
page = st.sidebar.radio(
    "Navigate to:",
    [
        "🏠 Home / Dashboard",
        "🔍 Browse & Filter Listings",
        "📞 Contact Directory",
        "🛠️ Manage Listings (CRUD)",
        "📊 SQL Query Explorer (15 Queries)",
        "📈 Insights & Visualizations",
    ],
)

st.sidebar.markdown("---")
st.sidebar.caption(
    "Built with Python, SQL (SQLite) and Streamlit — connecting surplus food "
    "providers with people and organizations facing food insecurity."
)

# ---------------------------------------------------------------------------
# HOME / DASHBOARD
# ---------------------------------------------------------------------------
if page == "🏠 Home / Dashboard":
    st.title("Local Food Wastage Management System")
    st.write(
        "Restaurants, grocery stores, supermarkets and catering services often have "
        "surplus food to give away, while NGOs, shelters and individuals need it. "
        "This app connects the two sides, backed by a live SQL database."
    )

    col1, col2, col3, col4 = st.columns(4)
    total_qty = run_query("SELECT SUM(Quantity) AS q FROM food_listings").iloc[0, 0]
    total_providers = run_query("SELECT COUNT(*) AS c FROM providers").iloc[0, 0]
    total_receivers = run_query("SELECT COUNT(*) AS c FROM receivers").iloc[0, 0]
    total_claims = run_query("SELECT COUNT(*) AS c FROM claims").iloc[0, 0]

    col1.metric("Total Food Quantity Available", f"{int(total_qty):,}")
    col2.metric("Registered Providers", f"{int(total_providers):,}")
    col3.metric("Registered Receivers", f"{int(total_receivers):,}")
    col4.metric("Total Claims Made", f"{int(total_claims):,}")

    st.markdown("---")

    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Claim Status Breakdown")
        status_df = run_query(
            "SELECT Status, COUNT(*) AS Count FROM claims GROUP BY Status"
        )
        chart = (
            alt.Chart(status_df)
            .mark_arc(innerRadius=60)
            .encode(
                theta="Count",
                color="Status",
                tooltip=["Status", "Count"],
            )
        )
        st.altair_chart(chart, use_container_width=True)

    with col_right:
        st.subheader("Top 10 Cities by Food Listings")
        city_df = run_query(
            """
            SELECT Location AS City, COUNT(*) AS Listings
            FROM food_listings
            GROUP BY Location
            ORDER BY Listings DESC
            LIMIT 10
            """
        )
        chart = (
            alt.Chart(city_df)
            .mark_bar()
            .encode(
                x=alt.X("Listings:Q"),
                y=alt.Y("City:N", sort="-x"),
                tooltip=["City", "Listings"],
            )
        )
        st.altair_chart(chart, use_container_width=True)

# ---------------------------------------------------------------------------
# BROWSE & FILTER LISTINGS
# ---------------------------------------------------------------------------
elif page == "🔍 Browse & Filter Listings":
    st.title("Browse & Filter Available Food")
    st.write("Filter surplus food listings by city, provider, food type, and meal type.")

    cities = ["All"] + sorted(
        run_query("SELECT DISTINCT Location FROM food_listings")["Location"].tolist()
    )
    providers_list = ["All"] + sorted(
        run_query("SELECT DISTINCT Name FROM providers")["Name"].tolist()
    )
    food_types = ["All"] + sorted(
        run_query("SELECT DISTINCT Food_Type FROM food_listings")["Food_Type"].tolist()
    )
    meal_types = ["All"] + sorted(
        run_query("SELECT DISTINCT Meal_Type FROM food_listings")["Meal_Type"].tolist()
    )

    f1, f2, f3, f4 = st.columns(4)
    sel_city = f1.selectbox("City", cities)
    sel_provider = f2.selectbox("Provider", providers_list)
    sel_food_type = f3.selectbox("Food Type", food_types)
    sel_meal_type = f4.selectbox("Meal Type", meal_types)

    query = """
        SELECT f.Food_ID, f.Food_Name, f.Quantity, f.Expiry_Date, f.Food_Type,
               f.Meal_Type, f.Location AS City, p.Name AS Provider_Name,
               p.Type AS Provider_Type, p.Contact
        FROM food_listings f
        JOIN providers p ON f.Provider_ID = p.Provider_ID
        WHERE 1=1
    """
    params = []
    if sel_city != "All":
        query += " AND f.Location = ?"
        params.append(sel_city)
    if sel_provider != "All":
        query += " AND p.Name = ?"
        params.append(sel_provider)
    if sel_food_type != "All":
        query += " AND f.Food_Type = ?"
        params.append(sel_food_type)
    if sel_meal_type != "All":
        query += " AND f.Meal_Type = ?"
        params.append(sel_meal_type)
    query += " ORDER BY f.Expiry_Date ASC"

    results = run_query(query, params)
    st.write(f"**{len(results)} listing(s) found**")
    st.dataframe(results, use_container_width=True, hide_index=True)

    st.download_button(
        "Download results as CSV",
        results.to_csv(index=False).encode("utf-8"),
        "filtered_food_listings.csv",
        "text/csv",
    )

# ---------------------------------------------------------------------------
# CONTACT DIRECTORY
# ---------------------------------------------------------------------------
elif page == "📞 Contact Directory":
    st.title("Contact Directory")
    st.write("Look up direct contact details for food providers and receivers.")

    tab1, tab2 = st.tabs(["Providers", "Receivers"])

    with tab1:
        cities = ["All"] + sorted(
            run_query("SELECT DISTINCT City FROM providers")["City"].tolist()
        )
        sel_city = st.selectbox("Filter providers by city", cities, key="prov_city")
        q = "SELECT Name, Type, City, Address, Contact FROM providers"
        params = []
        if sel_city != "All":
            q += " WHERE City = ?"
            params.append(sel_city)
        st.dataframe(run_query(q, params), use_container_width=True, hide_index=True)

    with tab2:
        cities_r = ["All"] + sorted(
            run_query("SELECT DISTINCT City FROM receivers")["City"].tolist()
        )
        sel_city_r = st.selectbox("Filter receivers by city", cities_r, key="recv_city")
        q = "SELECT Name, Type, City, Contact FROM receivers"
        params = []
        if sel_city_r != "All":
            q += " WHERE City = ?"
            params.append(sel_city_r)
        st.dataframe(run_query(q, params), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# CRUD MANAGEMENT
# ---------------------------------------------------------------------------
elif page == "🛠️ Manage Listings (CRUD)":
    st.title("Manage Food Listings")
    st.write("Add, update, or remove food listing records directly in the database.")

    crud_tab = st.tabs(["➕ Add Listing", "✏️ Update Listing", "🗑️ Delete Listing"])

    # --- CREATE ---
    with crud_tab[0]:
        st.subheader("Add a New Food Listing")
        with st.form("add_listing_form"):
            c1, c2 = st.columns(2)
            food_name = c1.text_input("Food Name")
            quantity = c2.number_input("Quantity", min_value=1, step=1)
            expiry = c1.date_input("Expiry Date", value=date.today())
            provider_id = c2.number_input("Provider ID", min_value=1, step=1)

            providers_lookup = run_query(
                "SELECT Provider_ID, Type, City FROM providers WHERE Provider_ID = ?",
                [int(provider_id)],
            )
            provider_type_default = (
                providers_lookup.iloc[0]["Type"] if not providers_lookup.empty else ""
            )
            location_default = (
                providers_lookup.iloc[0]["City"] if not providers_lookup.empty else ""
            )

            provider_type = c1.text_input("Provider Type", value=provider_type_default)
            location = c2.text_input("Location (City)", value=location_default)
            food_type = c1.selectbox(
                "Food Type", ["Vegetarian", "Non-Vegetarian", "Vegan"]
            )
            meal_type = c2.selectbox(
                "Meal Type", ["Breakfast", "Lunch", "Dinner", "Snacks"]
            )

            submitted = st.form_submit_button("Add Listing")
            if submitted:
                if not food_name or not providers_lookup.shape[0]:
                    st.error(
                        "Please provide a Food Name and a valid, existing Provider ID."
                    )
                else:
                    max_id = run_query(
                        "SELECT MAX(Food_ID) AS m FROM food_listings"
                    ).iloc[0, 0]
                    new_id = int(max_id) + 1
                    run_write(
                        """
                        INSERT INTO food_listings
                        (Food_ID, Food_Name, Quantity, Expiry_Date, Provider_ID,
                         Provider_Type, Location, Food_Type, Meal_Type)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            new_id,
                            food_name,
                            int(quantity),
                            expiry.strftime("%Y-%m-%d"),
                            int(provider_id),
                            provider_type,
                            location,
                            food_type,
                            meal_type,
                        ],
                    )
                    st.success(f"Listing added successfully with Food_ID = {new_id}")

    # --- UPDATE ---
    with crud_tab[1]:
        st.subheader("Update an Existing Listing")
        all_ids = run_query("SELECT Food_ID FROM food_listings ORDER BY Food_ID")[
            "Food_ID"
        ].tolist()
        sel_id = st.selectbox("Select Food_ID to update", all_ids)
        current = run_query(
            "SELECT * FROM food_listings WHERE Food_ID = ?", [int(sel_id)]
        )
        if not current.empty:
            row = current.iloc[0]
            with st.form("update_form"):
                new_quantity = st.number_input(
                    "Quantity", min_value=0, value=int(row["Quantity"]), step=1
                )
                new_food_type = st.selectbox(
                    "Food Type",
                    ["Vegetarian", "Non-Vegetarian", "Vegan"],
                    index=["Vegetarian", "Non-Vegetarian", "Vegan"].index(
                        row["Food_Type"]
                    ),
                )
                update_submitted = st.form_submit_button("Update Listing")
                if update_submitted:
                    run_write(
                        "UPDATE food_listings SET Quantity = ?, Food_Type = ? WHERE Food_ID = ?",
                        [int(new_quantity), new_food_type, int(sel_id)],
                    )
                    st.success(f"Food_ID {sel_id} updated successfully.")

    # --- DELETE ---
    with crud_tab[2]:
        st.subheader("Delete a Listing")
        all_ids_del = run_query("SELECT Food_ID FROM food_listings ORDER BY Food_ID")[
            "Food_ID"
        ].tolist()
        del_id = st.selectbox(
            "Select Food_ID to delete", all_ids_del, key="delete_select"
        )
        st.warning("This action permanently removes the listing from the database.")
        if st.button("Delete Listing", type="primary"):
            run_write("DELETE FROM food_listings WHERE Food_ID = ?", [int(del_id)])
            st.success(f"Food_ID {del_id} deleted successfully.")

    st.markdown("---")
    st.subheader("Current Food Listings")
    st.dataframe(
        run_query("SELECT * FROM food_listings ORDER BY Food_ID"),
        use_container_width=True,
        hide_index=True,
    )

# ---------------------------------------------------------------------------
# SQL QUERY EXPLORER
# ---------------------------------------------------------------------------
elif page == "📊 SQL Query Explorer (15 Queries)":
    st.title("SQL Query Explorer")
    st.write(
        "All 15 analytical questions from the project brief, backed by live SQL "
        "queries against `food_wastage.db`."
    )

    QUERIES = {
        "1. Providers & receivers per city": """
            SELECT City,
                   (SELECT COUNT(*) FROM providers p WHERE p.City = c.City) AS Total_Providers,
                   (SELECT COUNT(*) FROM receivers r WHERE r.City = c.City) AS Total_Receivers
            FROM (SELECT City FROM providers UNION SELECT City FROM receivers) c
            ORDER BY Total_Providers DESC;
        """,
        "2. Provider type contributing the most food": """
            SELECT Provider_Type, SUM(Quantity) AS Total_Quantity
            FROM food_listings
            GROUP BY Provider_Type
            ORDER BY Total_Quantity DESC;
        """,
        "3. Contact info of providers in a city": """
            SELECT Name, Type, City, Contact FROM providers ORDER BY City;
        """,
        "4. Receivers who claimed the most food": """
            SELECT r.Receiver_ID, r.Name, COUNT(c.Claim_ID) AS Total_Claims
            FROM claims c JOIN receivers r ON c.Receiver_ID = r.Receiver_ID
            GROUP BY r.Receiver_ID, r.Name
            ORDER BY Total_Claims DESC LIMIT 15;
        """,
        "5. Total quantity of food available": """
            SELECT SUM(Quantity) AS Total_Quantity_Available FROM food_listings;
        """,
        "6. City with highest number of food listings": """
            SELECT Location AS City, COUNT(*) AS Total_Listings
            FROM food_listings GROUP BY Location
            ORDER BY Total_Listings DESC LIMIT 15;
        """,
        "7. Most commonly available food types": """
            SELECT Food_Type, COUNT(*) AS Count
            FROM food_listings GROUP BY Food_Type ORDER BY Count DESC;
        """,
        "8. Claims made per food item": """
            SELECT f.Food_ID, f.Food_Name, COUNT(c.Claim_ID) AS Total_Claims
            FROM food_listings f LEFT JOIN claims c ON f.Food_ID = c.Food_ID
            GROUP BY f.Food_ID, f.Food_Name
            ORDER BY Total_Claims DESC LIMIT 15;
        """,
        "9. Provider with most successful claims": """
            SELECT p.Provider_ID, p.Name, COUNT(c.Claim_ID) AS Successful_Claims
            FROM claims c
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            JOIN providers p ON f.Provider_ID = p.Provider_ID
            WHERE c.Status = 'Completed'
            GROUP BY p.Provider_ID, p.Name
            ORDER BY Successful_Claims DESC LIMIT 15;
        """,
        "10. % of claims completed vs pending vs cancelled": """
            SELECT Status, COUNT(*) AS Count,
                   ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM claims), 2) AS Percentage
            FROM claims GROUP BY Status;
        """,
        "11. Average quantity of food claimed per receiver": """
            SELECT r.Receiver_ID, r.Name, ROUND(AVG(f.Quantity), 2) AS Avg_Quantity_Claimed
            FROM claims c
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            JOIN receivers r ON c.Receiver_ID = r.Receiver_ID
            GROUP BY r.Receiver_ID, r.Name
            ORDER BY Avg_Quantity_Claimed DESC LIMIT 15;
        """,
        "12. Most claimed meal type": """
            SELECT f.Meal_Type, COUNT(c.Claim_ID) AS Total_Claims
            FROM claims c JOIN food_listings f ON c.Food_ID = f.Food_ID
            GROUP BY f.Meal_Type ORDER BY Total_Claims DESC;
        """,
        "13. Total quantity of food donated by each provider": """
            SELECT p.Provider_ID, p.Name, SUM(f.Quantity) AS Total_Quantity_Donated
            FROM food_listings f JOIN providers p ON f.Provider_ID = p.Provider_ID
            GROUP BY p.Provider_ID, p.Name
            ORDER BY Total_Quantity_Donated DESC LIMIT 15;
        """,
        "14. Food items nearing expiry": """
            SELECT Food_ID, Food_Name, Quantity, Expiry_Date, Location
            FROM food_listings
            WHERE date(Expiry_Date) <= date((SELECT MIN(Expiry_Date) FROM food_listings), '+3 days')
            ORDER BY Expiry_Date ASC LIMIT 15;
        """,
        "15. Cities generating the most claims": """
            SELECT f.Location AS City, COUNT(c.Claim_ID) AS Total_Claims
            FROM claims c JOIN food_listings f ON c.Food_ID = f.Food_ID
            GROUP BY f.Location ORDER BY Total_Claims DESC LIMIT 15;
        """,
    }

    selected_q = st.selectbox("Choose a query to run", list(QUERIES.keys()))
    with st.expander("View SQL"):
        st.code(QUERIES[selected_q].strip(), language="sql")

    result_df = run_query(QUERIES[selected_q])
    st.dataframe(result_df, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# INSIGHTS & VISUALIZATIONS
# ---------------------------------------------------------------------------
elif page == "📈 Insights & Visualizations":
    st.title("Insights & Visualizations")

    st.subheader("Food Type Distribution")
    ft_df = run_query(
        "SELECT Food_Type, COUNT(*) AS Count FROM food_listings GROUP BY Food_Type"
    )
    st.altair_chart(
        alt.Chart(ft_df)
        .mark_bar()
        .encode(x="Food_Type", y="Count", tooltip=["Food_Type", "Count"], color="Food_Type"),
        use_container_width=True,
    )

    st.subheader("Meal Type Distribution")
    mt_df = run_query(
        "SELECT Meal_Type, COUNT(*) AS Count FROM food_listings GROUP BY Meal_Type"
    )
    st.altair_chart(
        alt.Chart(mt_df)
        .mark_bar()
        .encode(x="Meal_Type", y="Count", tooltip=["Meal_Type", "Count"], color="Meal_Type"),
        use_container_width=True,
    )

    st.subheader("Provider Type Contribution (Total Quantity)")
    pt_df = run_query(
        """
        SELECT Provider_Type, SUM(Quantity) AS Total_Quantity
        FROM food_listings GROUP BY Provider_Type
        """
    )
    st.altair_chart(
        alt.Chart(pt_df)
        .mark_bar()
        .encode(
            x="Provider_Type",
            y="Total_Quantity",
            tooltip=["Provider_Type", "Total_Quantity"],
            color="Provider_Type",
        ),
        use_container_width=True,
    )

    st.subheader("Top 10 Providers by Total Quantity Donated")
    top_prov_df = run_query(
        """
        SELECT p.Name, SUM(f.Quantity) AS Total_Quantity_Donated
        FROM food_listings f JOIN providers p ON f.Provider_ID = p.Provider_ID
        GROUP BY p.Name ORDER BY Total_Quantity_Donated DESC LIMIT 10
        """
    )
    st.altair_chart(
        alt.Chart(top_prov_df)
        .mark_bar()
        .encode(
            x="Total_Quantity_Donated",
            y=alt.Y("Name", sort="-x"),
            tooltip=["Name", "Total_Quantity_Donated"],
        ),
        use_container_width=True,
    )

st.sidebar.markdown("---")
st.sidebar.caption(f"Database file: `{os.path.basename(DB_PATH)}` · Last loaded: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
