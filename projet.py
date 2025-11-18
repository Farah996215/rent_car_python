import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, date, timedelta
import mysql.connector
from mysql.connector import Error

# Database Configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'your_password',
    'database': 'car_rental_py'
}

def create_database_connection():
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        messagebox.showerror("Database Error", f"Error connecting to database: {e}\n\nPlease make sure:\n1. WAMP is running\n2. Database 'car_rental_db' exists\n3. Username and password are correct")
        return None

def test_database_connection():
    connection = create_database_connection()
    if not connection:
        return False
    
    try:
        cursor = connection.cursor()
        
        # Check if tables exist
        cursor.execute("SHOW TABLES")
        tables = [table[0] for table in cursor.fetchall()]
        
        if 'cars' not in tables or 'rentals' not in tables:
            messagebox.showerror(
                "Database Error", 
                "Required tables not found!\n\nPlease run the SQL script in phpMyAdmin first."
            )
            cursor.close()
            connection.close()
            return False
        
        cursor.close()
        connection.close()
        return True
    except Error as e:
        messagebox.showerror("Database Error", f"Error checking database: {e}")
        return False

def get_all_cars():
    """Fetch all cars from database"""
    connection = create_database_connection()
    if not connection:
        return {}
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT name, price_per_day, available FROM cars ORDER BY name")
        cars_data = cursor.fetchall()
        
        cars = {}
        for car in cars_data:
            cars[car['name']] = {
                'price': float(car['price_per_day']),
                'available': bool(car['available'])
            }
        
        cursor.close()
        connection.close()
        return cars
    except Error as e:
        messagebox.showerror("Database Error", f"Error fetching cars: {e}")
        return {}

def get_active_rentals(car_name):
    """Get active rentals for a specific car"""
    connection = create_database_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT customer_name, start_date, end_date, days, total_price, id
            FROM rentals
            WHERE car_name = %s AND is_active = TRUE
            ORDER BY start_date
        """, (car_name,))
        rentals = cursor.fetchall()
        cursor.close()
        connection.close()
        return rentals
    except Error as e:
        messagebox.showerror("Database Error", f"Error fetching rentals: {e}")
        return []

def check_availability(car_name, start_date, end_date):
    """Check if car is available for given dates"""
    rentals = get_active_rentals(car_name)
    
    for rental in rentals:
        rental_start = rental['start_date']
        rental_end = rental['end_date']
        if start_date <= rental_end and end_date >= rental_start:
            return False, rental
    return True, None

def save_rental(customer_name, car_name, start_date, end_date, days, total):
    """Save rental to database"""
    connection = create_database_connection()
    if not connection:
        return False
    
    try:
        cursor = connection.cursor()
        cursor.execute("""
            INSERT INTO rentals (car_name, customer_name, start_date, end_date, days, total_price)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (car_name, customer_name, start_date, end_date, days, total))
        
        # Update car availability
        cursor.execute("""
            UPDATE cars SET available = FALSE WHERE name = %s
        """, (car_name,))
        
        connection.commit()
        cursor.close()
        connection.close()
        return True
    except Error as e:
        messagebox.showerror("Database Error", f"Error saving rental: {e}")
        return False

def return_car_rental(rental_id, car_name):
    """Mark rental as returned"""
    connection = create_database_connection()
    if not connection:
        return False
    
    try:
        cursor = connection.cursor()
        cursor.execute("""
            UPDATE rentals SET is_active = FALSE WHERE id = %s
        """, (rental_id,))
        
        # Check if there are other active rentals for this car
        cursor.execute("""
            SELECT COUNT(*) FROM rentals 
            WHERE car_name = %s AND is_active = TRUE
        """, (car_name,))
        
        active_count = cursor.fetchone()[0]
        
        # If no active rentals, mark car as available
        if active_count == 0:
            cursor.execute("""
                UPDATE cars SET available = TRUE WHERE name = %s
            """, (car_name,))
        
        connection.commit()
        cursor.close()
        connection.close()
        return True
    except Error as e:
        messagebox.showerror("Database Error", f"Error returning car: {e}")
        return False

def get_rental_history():
    """Get all rental history"""
    connection = create_database_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT rental_date, customer_name, car_name, days, total_price, 
                   start_date, end_date, is_active
            FROM rentals
            ORDER BY rental_date DESC
        """)
        history = cursor.fetchall()
        cursor.close()
        connection.close()
        return history
    except Error as e:
        messagebox.showerror("Database Error", f"Error fetching history: {e}")
        return []

# GUI Application
root = tk.Tk()
root.title("Car Rental System")
root.geometry("800x600")

# Test database connection before starting
if not test_database_connection():
    messagebox.showwarning(
        "Setup Required",
        "Please:\n1. Start WAMP Server\n2. Open phpMyAdmin\n3. Run the SQL script to create database and tables\n4. Restart this application"
    )
    root.quit()

# Global variables
cars = get_all_cars()

def update_cars_from_db():
    """Refresh cars data from database"""
    global cars
    cars = get_all_cars()
    # Update combo box values
    car_combo['values'] = list(cars.keys())

def update_price(event=None):
    """Update price calculation"""
    try:
        car = car_var.get()
        days = int(days_entry.get())
        if car and days > 0:
            price = cars[car]["price"] * days
            price_label.config(text=f"Total Price: DT{price}")
    except:
        price_label.config(text="Total Price: DT0")

def update_car_list():
    """Update car listbox"""
    car_listbox.delete(0, tk.END)
    update_cars_from_db()
    for car in cars:
        status = "Available" if cars[car]["available"] else "Rented"
        text = f"{car} - DT{cars[car]['price']}/day - {status}"
        car_listbox.insert(tk.END, text)

def rent_car():
    """Handle car rental"""
    name = name_entry.get().strip()
    car = car_var.get()
    
    try:
        days = int(days_entry.get())
    except:
        messagebox.showerror("Error", "Please enter valid number of days")
        return
    
    try:
        start_date = datetime.strptime(start_date_entry.get(), "%Y-%m-%d").date()
    except:
        messagebox.showerror("Error", "Please enter valid start date (YYYY-MM-DD)")
        return
    
    if not name:
        messagebox.showerror("Error", "Please enter customer name")
        return
    
    if not car:
        messagebox.showerror("Error", "Please select a car")
        return
    
    if days <= 0:
        messagebox.showerror("Error", "Days must be greater than 0")
        return
    
    end_date = start_date + timedelta(days=days-1)
    
    # Check availability
    available, conflicting_rental = check_availability(car, start_date, end_date)
    
    if not available:
        conflict_start = conflicting_rental["start_date"].strftime("%Y-%m-%d")
        conflict_end = conflicting_rental["end_date"].strftime("%Y-%m-%d")
        conflict_customer = conflicting_rental["customer_name"]
        message = f"""This car is already rented!

Car: {car}
Rented by: {conflict_customer}
Period: {conflict_start} to {conflict_end}

Please choose different dates or another car."""
        messagebox.showerror("Car Not Available", message)
        return
    
    total = cars[car]["price"] * days
    
    # Save to database
    if save_rental(name, car, start_date, end_date, days, total):
        message = f"""Car rented successfully!

Customer: {name}
Car: {car}
Start Date: {start_date.strftime("%Y-%m-%d")}
End Date: {end_date.strftime("%Y-%m-%d")}
Days: {days}
Total: DT{total}"""
        messagebox.showinfo("Success", message)
        
        # Clear form
        name_entry.delete(0, tk.END)
        car_var.set("")
        days_entry.delete(0, tk.END)
        start_date_entry.delete(0, tk.END)
        start_date_entry.insert(0, date.today().strftime("%Y-%m-%d"))
        price_label.config(text="Total Price: DT0")
        update_car_list()

def view_history():
    """Display rental history"""
    history = get_rental_history()
    
    if not history:
        messagebox.showinfo("History", "No rental history yet!")
        return
    
    history_window = tk.Toplevel(root)
    history_window.title("Rental History")
    history_window.geometry("900x500")
    history_window.configure(bg="white")
    
    tk.Label(
        history_window, 
        text="RENTAL HISTORY", 
        font=("Arial", 16, "bold"), 
        bg="blue", 
        fg="white", 
        pady=10
    ).pack(fill=tk.X)
    
    # Create frame for text area with scrollbars
    text_frame = tk.Frame(history_window)
    text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    
    text_area = tk.Text(text_frame, font=("Courier", 9), bg="white", fg="black", wrap=tk.NONE)
    scrollbar_y = tk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_area.yview)
    scrollbar_x = tk.Scrollbar(text_frame, orient=tk.HORIZONTAL, command=text_area.xview)
    
    text_area.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
    
    scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
    scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
    text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    
    # Format history
    content = f"{'Date':<20} | {'Customer':<20} | {'Car':<20} | {'Days':<5} | {'Total':<10} | {'Period':<25} | {'Status':<10}\n"
    content += "=" * 140 + "\n"
    
    for record in history:
        rental_date = record['rental_date'].strftime("%Y-%m-%d %H:%M:%S")
        status = "Active" if record['is_active'] else "Returned"
        period = f"{record['start_date']} to {record['end_date']}"
        content += f"{rental_date:<20} | {record['customer_name']:<20} | {record['car_name']:<20} | {record['days']:<5} | DT{record['total_price']:<9.2f} | {period:<25} | {status:<10}\n"
    
    text_area.insert(1.0, content)
    text_area.config(state=tk.DISABLED)

def return_car():
    """Handle car return"""
    car = car_var.get()
    
    if not car:
        messagebox.showerror("Error", "Please select a car to return")
        return
    
    rentals = get_active_rentals(car)
    
    if not rentals:
        messagebox.showerror("Error", "This car has no active rentals")
        return
    
    return_window = tk.Toplevel(root)
    return_window.title(f"Return Car - {car}")
    return_window.geometry("600x400")
    return_window.configure(bg="white")
    
    tk.Label(
        return_window, 
        text="Select Rental to Return", 
        font=("Arial", 14, "bold"), 
        bg="blue", 
        fg="white", 
        pady=10
    ).pack(fill=tk.X)
    
    listbox = tk.Listbox(return_window, font=("Arial", 10))
    listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    
    for rental in rentals:
        text = f"{rental['customer_name']} | {rental['start_date']} to {rental['end_date']} | DT{rental['total_price']}"
        listbox.insert(tk.END, text)
    
    def confirm_return():
        selection = listbox.curselection()
        if not selection:
            messagebox.showerror("Error", "Please select a rental to return")
            return
        
        index = selection[0]
        rental_id = rentals[index]['id']
        
        if return_car_rental(rental_id, car):
            messagebox.showinfo("Success", f"{car} has been returned successfully!")
            return_window.destroy()
            car_var.set("")
            update_car_list()
    
    tk.Button(
        return_window, 
        text="Return Selected", 
        font=("Arial", 12, "bold"), 
        bg="red", 
        fg="white", 
        command=confirm_return
    ).pack(pady=10)

def show_rent_view():
    left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
    right_frame.pack_forget()

def show_available_cars():
    left_frame.pack_forget()
    right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    update_car_list()

# Menu Bar
menubar = tk.Menu(root)
root.config(menu=menubar)

view_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label="View", menu=view_menu)
view_menu.add_command(label="Rent Car", command=show_rent_view)
view_menu.add_command(label="Available Cars", command=show_available_cars)
view_menu.add_separator()
view_menu.add_command(label="View History", command=view_history)
view_menu.add_separator()
view_menu.add_command(label="Exit", command=root.quit)

# Title
title = tk.Label(root, text="CAR RENTAL SYSTEM", font=("Arial", 24, "bold"), bg="blue", fg="white", pady=15)
title.pack(fill=tk.X)

# Main Frame
main_frame = tk.Frame(root, bg="white")
main_frame.pack(pady=20, padx=20, fill=tk.BOTH, expand=True)

# Left Frame (Rental Form)
left_frame = tk.Frame(main_frame, bg="white", relief=tk.RIDGE, bd=2)
left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

form_title = tk.Label(left_frame, text="Rent a Car", font=("Arial", 16, "bold"), bg="red", fg="white", pady=10)
form_title.pack(fill=tk.X)

tk.Label(left_frame, text="Customer Name:", font=("Arial", 11), bg="white").pack(pady=(15, 5))
name_entry = tk.Entry(left_frame, font=("Arial", 11), width=30)
name_entry.pack()

tk.Label(left_frame, text="Start Date (YYYY-MM-DD):", font=("Arial", 11), bg="white").pack(pady=(15, 5))
start_date_entry = tk.Entry(left_frame, font=("Arial", 11), width=30)
start_date_entry.pack()
start_date_entry.insert(0, date.today().strftime("%Y-%m-%d"))

tk.Label(left_frame, text="Select Car:", font=("Arial", 11), bg="white").pack(pady=(15, 5))
car_var = tk.StringVar()
car_combo = ttk.Combobox(left_frame, textvariable=car_var, font=("Arial", 11), width=28, state="readonly")
car_combo['values'] = list(cars.keys())
car_combo.pack()
car_combo.bind("<<ComboboxSelected>>", update_price)

tk.Label(left_frame, text="Number of Days:", font=("Arial", 11), bg="white").pack(pady=(15, 5))
days_entry = tk.Entry(left_frame, font=("Arial", 11), width=30)
days_entry.pack()
days_entry.bind("<KeyRelease>", update_price)

price_label = tk.Label(left_frame, text="Total Price: DT0", font=("Arial", 14, "bold"), bg="white", fg="blue")
price_label.pack(pady=20)

btn_frame = tk.Frame(left_frame, bg="white")
btn_frame.pack(pady=10)

rent_btn = tk.Button(btn_frame, text="Rent Car", font=("Arial", 12, "bold"), bg="blue", fg="white", width=12, command=rent_car)
rent_btn.pack(side=tk.LEFT, padx=5)

return_btn = tk.Button(btn_frame, text="Return Car", font=("Arial", 12, "bold"), bg="red", fg="white", width=12, command=return_car)
return_btn.pack(side=tk.LEFT, padx=5)

history_btn = tk.Button(btn_frame, text="View History", font=("Arial", 12, "bold"), bg="black", fg="white", width=12, command=view_history)
history_btn.pack(side=tk.LEFT, padx=5)

# Right Frame (Car List)
right_frame = tk.Frame(main_frame, bg="white", relief=tk.RIDGE, bd=2)

list_title = tk.Label(right_frame, text="Available Cars", font=("Arial", 16, "bold"), bg="black", fg="white", pady=10)
list_title.pack(fill=tk.X)

car_listbox = tk.Listbox(right_frame, font=("Arial", 11), bg="white", fg="black")
car_listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

back_btn = tk.Button(right_frame, text="Back to Rent Car", font=("Arial", 12, "bold"), bg="blue", fg="white", command=show_rent_view)
back_btn.pack(pady=10)

update_car_list()

root.mainloop()