import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog, ttk
from datetime import datetime, timedelta
import time
import threading
import pyttsx3
import winsound
import os
import json
import csv
from tkcalendar import Calendar
from PIL import Image, ImageTk
import customtkinter as ctk
import requests
from datetime import date
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
try:
    import pymongo
    from bson.objectid import ObjectId
except Exception:
    pymongo = None
    ObjectId = None
try:
    import openai
except Exception:
    openai = None

# Theme colors
THEME = {
    'bg_primary': '#E3F2FD',     # Light blue background
    'bg_secondary': '#FFFFFF',    # White
    'primary': '#1976D2',        # Blue
    'secondary': '#64B5F6',      # Light blue
    'accent': '#2196F3',         # Bright blue
    'text': '#2C3E50',          # Dark gray
    'text_light': '#7F8C8D',    # Light gray
    'success': '#4CAF50',       # Green
    'warning': '#FFA726',       # Orange
    'error': '#EF5350',         # Red
    'hover': '#1565C0'          # Darker blue for hover
}

# Email configuration for guardian notifications
EMAIL_CONFIG = {
    'smtp_server': 'smtp.gmail.com',
    'smtp_port': 587,
    'sender_email': 'emailsenderelderlyremainder07@gmail.com',
    'sender_password': 'qjymzvncuwuqqlhg',  # App password
    'sender_name': 'Elderly Care Reminder System'
}

# MongoDB setup
MONGODB_URI = "mongodb://localhost:27017"  # Use local MongoDB
client = None
db = None
collection = None
guardian_collection = None

if pymongo is not None:
    try:
        client = pymongo.MongoClient(MONGODB_URI, serverSelectionTimeoutMS=2000)
        # Test connection
        client.admin.command('ping')
        db = client['reminders_db']
        collection = db['reminders']
        collection.create_index('time')
        guardian_collection = db['guardians']
        print("✓ MongoDB connected successfully")
    except Exception as e:
        print(f"⚠ MongoDB connection failed: {e}")
        print("Running in offline mode...")
        client = None
        db = None
        collection = None
        guardian_collection = None
else:
    print("⚠ pymongo not available. Running in offline mode...")

# Voice engine setup
engine = pyttsx3.init()
engine.setProperty('rate', 150)  # Slightly slower for better clarity

class CustomButton(tk.Button):
    def __init__(self, master=None, **kwargs):
        super().__init__(master, **kwargs)
        self.default_bg = kwargs.get('bg') or kwargs.get('background') or THEME['bg_secondary']
        self.configure(
            relief=tk.FLAT,
            bd=0,
            padx=15,
            pady=8,
            font=('Segoe UI', 11),
            cursor='hand2'
        )
        self.bind('<Enter>', self.on_enter)
        self.bind('<Leave>', self.on_leave)
        
    def on_enter(self, e):
        if not self['state'] == 'disabled':
            self.configure(background=THEME['hover'])
            
    def on_leave(self, e):
        if not self['state'] == 'disabled':
            self.configure(background=self.default_bg)

class ReminderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Elderly Care Reminder System")
        self.root.geometry("1000x700")
        self.root.configure(bg=THEME['bg_primary'])
        
        # Show loading screen
        self.show_loading_screen()
        
        # Refresh database connection and load all data
        self.refresh_database()
        
        # Initialize components
        self.setup_styles()
        self.create_main_frame()
        self.create_sidebar()
        self.create_content_area()
        self.load_reminders()
        
        # Close loading screen
        self.close_loading_screen()
        
        # Start reminder checker
        self.checker_thread = threading.Thread(target=self.check_reminders, daemon=True)
        self.checker_thread.start()
    
    def show_loading_screen(self):
        """Show a loading screen while database refreshes"""
        self.loading_frame = tk.Frame(self.root, bg=THEME['bg_primary'])
        self.loading_frame.pack(fill='both', expand=True)
        
        tk.Label(
            self.loading_frame,
            text="🔄 Loading Elderly Care Reminder System...",
            font=('Segoe UI', 18, 'bold'),
            bg=THEME['bg_primary'],
            fg=THEME['primary']
        ).pack(pady=200)
        
        tk.Label(
            self.loading_frame,
            text="Refreshing database and loading reminders...",
            font=('Segoe UI', 12),
            bg=THEME['bg_primary'],
            fg=THEME['text_light']
        ).pack()
        
        self.root.update()
    
    def close_loading_screen(self):
        """Remove loading screen"""
        if hasattr(self, 'loading_frame'):
            self.loading_frame.destroy()
    
    def refresh_database(self):
        """Refresh database connection and load all data"""
        try:
            print("🔄 Refreshing database connection...")
            
            # Test MongoDB connection
            client.admin.command('ping')
            print("✅ MongoDB connection successful")
            
            # Load all reminders from database
            reminder_count = collection.count_documents({})
            print(f"📋 Found {reminder_count} reminders in database")
            
            # Load all guardians
            guardian_count = guardian_collection.count_documents({})
            print(f"👥 Found {guardian_count} guardians in database")
            
            # Clean up old missed reminders (older than 7 days)
            seven_days_ago = datetime.now() - timedelta(days=7)
            deleted = collection.delete_many({
                'status': 'missed',
                'created_at': {'$lt': seven_days_ago}
            })
            if deleted.deleted_count > 0:
                print(f"🗑️ Cleaned up {deleted.deleted_count} old missed reminders")
            
            print("✅ Database refresh complete")
            
        except Exception as e:
            print(f"❌ Database refresh error: {str(e)}")
            messagebox.showerror(
                "Database Error",
                f"Failed to connect to database:\n{str(e)}\n\nPlease check your internet connection."
            )

    def setup_styles(self):
        # Configure ttk styles
        style = ttk.Style()
        style.theme_use('clam')
        
        # Treeview style
        style.configure(
            "Treeview",
            background=THEME['bg_secondary'],
            foreground=THEME['text'],
            rowheight=40,
            fieldbackground=THEME['bg_secondary']
        )
        style.configure(
            "Treeview.Heading",
            background=THEME['primary'],
            foreground="white",
            relief="flat",
            font=('Segoe UI', 11, 'bold')
        )
        style.map("Treeview",
            background=[('selected', THEME['secondary'])],
            foreground=[('selected', 'white')]
        )

    def create_main_frame(self):
        self.main_frame = tk.Frame(self.root, bg=THEME['bg_primary'])
        self.main_frame.pack(fill='both', expand=True)
        
        # Header with app title
        header = tk.Frame(self.main_frame, bg=THEME['primary'], height=60)
        header.pack(fill='x')
        header.pack_propagate(False)
        
        title = tk.Label(
            header,
            text="🏡 Elderly Care Reminder System",
            font=('Segoe UI', 20, 'bold'),
            bg=THEME['primary'],
            fg='white'
        )
        title.pack(side='left', padx=20)
        
        # User profile section
        profile_frame = tk.Frame(header, bg=THEME['primary'])
        profile_frame.pack(side='right', padx=20)
        
        tk.Label(
            profile_frame,
            text="👤 Welcome",
            font=('Segoe UI', 12),
            bg=THEME['primary'],
            fg='white'
        ).pack(side='right')

    def create_sidebar(self):
        sidebar = tk.Frame(self.main_frame, bg=THEME['bg_secondary'], width=250)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        
        # Menu items
        menu_items = [
            ("📋 Dashboard", self.show_dashboard),
            ("⏰ Reminders", self.show_reminders),
            ("👥 Guardians", self.show_guardians),
            ("📊 Statistics", self.show_statistics),
            ("⚙️ Settings", self.show_settings)
        ]
        
        for text, command in menu_items:
            btn = CustomButton(
                sidebar,
                text=text,
                font=('Segoe UI', 12),
                bg=THEME['bg_secondary'],
                fg=THEME['text'],
                anchor='w',
                command=command,
                width=25
            )
            btn.pack(pady=5, padx=10)

    def create_content_area(self):
        self.content_frame = tk.Frame(self.main_frame, bg=THEME['bg_primary'])
        self.content_frame.pack(side='right', fill='both', expand=True)
        
        # Create reminder form
        self.create_reminder_form()
        
        # Create reminder list
        self.create_reminder_list()
        
        # Create calendar widget
        self.create_calendar()

    def create_reminder_form(self):
        form_frame = tk.Frame(self.content_frame, bg=THEME['bg_primary'], pady=20)
        form_frame.pack(fill='x', padx=30)
        
        tk.Label(
            form_frame,
            text="Add New Reminder",
            font=('Segoe UI', 16, 'bold'),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).pack()
        
        # Input fields
        input_frame = tk.Frame(form_frame, bg=THEME['bg_primary'])
        input_frame.pack(pady=10)
        
        # Reminder text
        tk.Label(
            input_frame,
            text="Reminder:",
            font=('Segoe UI', 12),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).grid(row=0, column=0, padx=5, pady=5)
        
        self.reminder_entry = tk.Entry(
            input_frame,
            font=('Segoe UI', 12),
            width=40,
            relief='solid',
            bd=1
        )
        self.reminder_entry.grid(row=0, column=1, padx=5, pady=5)
        
        # Time input
        tk.Label(
            input_frame,
            text="Time (HH:MM):",
            font=('Segoe UI', 12),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).grid(row=1, column=0, padx=5, pady=5)
        
        self.time_entry = tk.Entry(
            input_frame,
            font=('Segoe UI', 12),
            width=15,
            relief='solid',
            bd=1
        )
        self.time_entry.grid(row=1, column=1, padx=5, pady=5, sticky='w')
        
        # Category selection
        tk.Label(
            input_frame,
            text="Category:",
            font=('Segoe UI', 12),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).grid(row=2, column=0, padx=5, pady=5)
        
        categories = ['Medication', 'Exercise', 'Meals', 'Appointments', 'Social', 'Other']
        self.category_var = tk.StringVar(value=categories[0])
        category_menu = ttk.Combobox(
            input_frame,
            textvariable=self.category_var,
            values=categories,
            font=('Segoe UI', 12),
            state='readonly',
            width=20
        )
        category_menu.grid(row=2, column=1, padx=5, pady=5, sticky='w')
        
        # Priority selection
        tk.Label(
            input_frame,
            text="Priority:",
            font=('Segoe UI', 12),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).grid(row=3, column=0, padx=5, pady=5)
        
        self.priority_var = tk.StringVar(value="Normal")
        for i, priority in enumerate(["High", "Normal", "Low"]):
            tk.Radiobutton(
                input_frame,
                text=priority,
                variable=self.priority_var,
                value=priority,
                font=('Segoe UI', 11),
                bg=THEME['bg_primary']
            ).grid(row=3, column=i+1, padx=5, pady=5)
        
        # Add button
        CustomButton(
            form_frame,
            text="Add Reminder",
            font=('Segoe UI', 12, 'bold'),
            bg=THEME['primary'],
            fg='white',
            command=self.add_reminder,
            width=20
        ).pack(pady=10)

    def create_reminder_list(self):
        list_frame = tk.Frame(self.content_frame, bg=THEME['bg_primary'])
        list_frame.pack(fill='both', expand=True, padx=30, pady=10)
        
        # Tree view
        self.tree = ttk.Treeview(
            list_frame,
            columns=("Category", "Text", "Time", "Priority", "Status"),
            show="headings",
            height=10
        )
        
        # Define columns
        self.tree.heading("Category", text="Category")
        self.tree.heading("Text", text="Reminder")
        self.tree.heading("Time", text="Time")
        self.tree.heading("Priority", text="Priority")
        self.tree.heading("Status", text="Status")
        
        self.tree.column("Category", width=100)
        self.tree.column("Text", width=300)
        self.tree.column("Time", width=100, anchor="center")
        self.tree.column("Priority", width=100, anchor="center")
        self.tree.column("Status", width=100, anchor="center")
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def create_calendar(self):
        calendar_frame = tk.Frame(self.content_frame, bg=THEME['bg_primary'])
        calendar_frame.pack(fill='x', padx=30, pady=10)
        
        # Create left side for calendar
        cal_left = tk.Frame(calendar_frame, bg=THEME['bg_primary'])
        cal_left.pack(side='left', fill='both', expand=True)
        
        # Calendar controls
        controls_frame = tk.Frame(cal_left, bg=THEME['bg_primary'])
        controls_frame.pack(fill='x', pady=(0, 5))
        
        # Previous month button
        CustomButton(
            controls_frame,
            text="◀",
            bg=THEME['secondary'],
            fg='white',
            command=self.prev_month,
            width=3
        ).pack(side='left', padx=5)
        
        # Month/Year label
        self.cal_label = tk.Label(
            controls_frame,
            text="",
            font=('Segoe UI', 12, 'bold'),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        )
        self.cal_label.pack(side='left', expand=True)
        
        # Next month button
        CustomButton(
            controls_frame,
            text="▶",
            bg=THEME['secondary'],
            fg='white',
            command=self.next_month,
            width=3
        ).pack(side='right', padx=5)
        
        # Create the calendar widget
        self.cal = Calendar(
            cal_left,
            selectmode='day',
            year=datetime.now().year,
            month=datetime.now().month,
            day=datetime.now().day,
            background=THEME['primary'],
            foreground='white',
            borderwidth=0,
            showweeknumbers=False,
            firstweekday='sunday'
        )
        self.cal.pack(padx=10, pady=5)
        
        # Bind selection event
        self.cal.bind('<<CalendarSelected>>', self.on_date_select)
        
        # Update calendar label
        self.update_calendar_label()
        
        # Mark days with reminders
        self.mark_reminder_days()
        
        # Quick actions panel
        actions_frame = tk.Frame(calendar_frame, bg=THEME['bg_primary'])
        actions_frame.pack(side='left', fill='both', expand=True, padx=10)
        
        tk.Label(
            actions_frame,
            text="Quick Actions",
            font=('Segoe UI', 14, 'bold'),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).pack(anchor='w', pady=5)
        
        actions = [
            ("🔍 Search Reminders", self.search_reminders),
            ("📱 Contact Guardian", self.contact_guardian),
            ("💊 Add Medication", lambda: self.quick_add_reminder("Medication")),
            ("🏥 Add Appointment", lambda: self.quick_add_reminder("Appointment")),
            ("📊 View Statistics", self.show_statistics)
        ]
        
        for text, command in actions:
            CustomButton(
                actions_frame,
                text=text,
                bg=THEME['secondary'],
                fg='white',
                command=command
            ).pack(fill='x', pady=2)

    # Reminder Management Methods
    def add_reminder(self):
        text = self.reminder_entry.get().strip()
        time_str = self.time_entry.get().strip()
        category = self.category_var.get()
        priority = self.priority_var.get()
        
        if not text or not time_str:
            messagebox.showwarning("Input Error", "Please fill in all fields!")
            return
            
        try:
            datetime.strptime(time_str, "%H:%M")
            reminder_data = {
                'text': text,
                'time': time_str,
                'category': category,
                'priority': priority,
                'status': 'pending',
                'created_at': datetime.now()
            }
            collection.insert_one(reminder_data)
            
            self.reminder_entry.delete(0, tk.END)
            self.time_entry.delete(0, tk.END)
            self.load_reminders()
            
            messagebox.showinfo("Success", "✅ Reminder added successfully!")
        except ValueError:
            messagebox.showerror("Invalid Time", "Please enter time in HH:MM format (24-hour).")

    def load_reminders(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        reminders = list(collection.find().sort('time', pymongo.ASCENDING))
        for reminder in reminders:
            status_icon = {
                'pending': '⏳',
                'completed': '✅',
                'missed': '❌'
            }.get(reminder.get('status', 'pending'), '⏳')
            
            self.tree.insert(
                '',
                'end',
                values=(
                    reminder.get('category', 'General'),
                    reminder.get('text', ''),
                    reminder.get('time', ''),
                    reminder.get('priority', 'Normal'),
                    f"{status_icon} {reminder.get('status', 'pending').title()}"
                ),
                tags=(reminder.get('status', 'pending'),)
            )
        
        # Configure tag colors
        self.tree.tag_configure('completed', foreground=THEME['success'])
        self.tree.tag_configure('missed', foreground=THEME['error'])
        self.tree.tag_configure('pending', foreground=THEME['text'])

    def check_reminders(self):
        last_report_date = None  # Track when the last daily report was sent
        
        while True:
            try:
                now = datetime.now()
                current_time = now.strftime("%H:%M")
                
                # Check if we need to send daily report (at 9:00 PM)
                if current_time == "21:00" and (last_report_date is None or last_report_date.date() != now.date()):
                    self.send_guardian_status_report()
                    last_report_date = now
                
                reminders = list(collection.find({
                    'time': current_time,
                    'status': 'pending'
                }))
                
                for reminder in reminders:
                    text = reminder.get('text', '')
                    category = reminder.get('category', '')
                    priority = reminder.get('priority', '')
                    
                    # Play sound based on priority
                    if priority == 'High':
                        winsound.Beep(1000, 1000)
                        time.sleep(0.5)
                        winsound.Beep(1000, 1000)
                    else:
                        winsound.Beep(800, 800)
                    
                    # Show notification
                    self.show_notification(text, category, priority)
                    
                    # Voice alert
                    engine.say(f"Reminder alert! {text}")
                    engine.runAndWait()
                    
                    # Update reminder status
                    collection.update_one(
                        {'_id': reminder['_id']},
                        {'$set': {'status': 'notified'}}
                    )
                    
                    # Notify guardian if it's a high priority reminder
                    if priority == 'High':
                        self.notify_guardian(reminder)
                    
                    time.sleep(60)
                    
                # Mark missed reminders
                past_reminders = collection.find({
                    'time': {'$lt': current_time},
                    'status': 'pending',
                    'created_at': {'$gte': now.replace(hour=0, minute=0, second=0, microsecond=0)}
                })
                
                for reminder in past_reminders:
                    collection.update_one(
                        {'_id': reminder['_id']},
                        {'$set': {'status': 'missed'}}
                    )
                
                time.sleep(30)
            except Exception as e:
                print(f"Error in reminder checker: {e}")
                time.sleep(30)

    def show_notification(self, text, category, priority):
        notif = tk.Toplevel(self.root)
        notif.title("Reminder Alert")
        notif.geometry("400x300")
        notif.configure(bg=THEME['bg_secondary'])
        
        # Make window appear on top
        notif.lift()
        notif.attributes('-topmost', True)
        
        # Add icon based on category
        icon = {
            'Medication': '💊',
            'Exercise': '🏃‍♂️',
            'Meals': '🍽️',
            'Appointments': '🏥',
            'Social': '👥'
        }.get(category, '📝')
        
        tk.Label(
            notif,
            text=icon,
            font=('Segoe UI', 48),
            bg=THEME['bg_secondary']
        ).pack(pady=(20, 10))
        
        tk.Label(
            notif,
            text=text,
            font=('Segoe UI', 14, 'bold'),
            bg=THEME['bg_secondary'],
            fg=THEME['text'],
            wraplength=350
        ).pack(pady=5)
        
        tk.Label(
            notif,
            text=f"Category: {category}",
            font=('Segoe UI', 12),
            bg=THEME['bg_secondary'],
            fg=THEME['text_light']
        ).pack(pady=2)
        
        if priority == 'High':
            tk.Label(
                notif,
                text="❗ High Priority",
                font=('Segoe UI', 12, 'bold'),
                bg=THEME['bg_secondary'],
                fg=THEME['error']
            ).pack(pady=2)
        
        # Buttons
        btn_frame = tk.Frame(notif, bg=THEME['bg_secondary'])
        btn_frame.pack(pady=15)
        
        CustomButton(
            btn_frame,
            text="✓ Complete",
            bg=THEME['success'],
            fg='white',
            command=lambda: (self.mark_complete(text), notif.destroy())
        ).pack(side='left', padx=5)
        
        CustomButton(
            btn_frame,
            text="⏰ Snooze",
            bg=THEME['warning'],
            fg='white',
            command=lambda: self.snooze_reminder(text, notif)
        ).pack(side='left', padx=5)

    def notify_guardian(self, reminder):
        """Send notifications to guardians for high-priority reminders"""
        try:
            guardians = list(guardian_collection.find())
            if not guardians:
                print("⚠️ No guardians found in database")
                return
            
            print(f"📧 Notifying {len(guardians)} guardian(s) about high-priority reminder...")
            
            message = f"""🚨 High Priority Reminder Alert

Reminder: {reminder.get('text')}
Time: {reminder.get('time')}
Category: {reminder.get('category')}
Priority: {reminder.get('priority')}

Please check on your loved one.

---
Sent by Elderly Care Reminder System
{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
            
            emails_sent = 0
            for guardian in guardians:
                if guardian.get('notify'):  # Only send if notifications are enabled
                    guardian_name = guardian.get('name', 'Guardian')
                    
                    # Send email if configured
                    if guardian.get('email'):
                        print(f"📧 Sending email to {guardian_name} ({guardian['email']})...")
                        success = self.send_email(
                            guardian['email'],
                            "🚨 Elderly Care Alert - High Priority Reminder",
                            message
                        )
                        if success:
                            emails_sent += 1
                    else:
                        print(f"⚠️ {guardian_name} has no email configured")
                    
                    # Send SMS if configured
                    if guardian.get('phone'):
                        self.send_sms(guardian['phone'], message)
                else:
                    print(f"ℹ️ Notifications disabled for {guardian.get('name', 'Guardian')}")
            
            print(f"✅ Sent {emails_sent} email notification(s)")
            
        except Exception as e:
            print(f"❌ Error notifying guardians: {str(e)}")
            import traceback
            traceback.print_exc()

    def send_completion_notification(self, reminder):
        """Send notification to guardians when a high-priority reminder is completed"""
        try:
            guardians = list(guardian_collection.find())
            if not guardians:
                print("⚠️ No guardians found in database")
                return
            
            print(f"📧 Sending completion notification to {len(guardians)} guardian(s)...")
            
            message = f"""✅ High Priority Reminder Completed

Good news! The following reminder has been completed:

Reminder: {reminder.get('text')}
Time: {reminder.get('time')}
Category: {reminder.get('category')}
Priority: {reminder.get('priority')}
Completed At: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}

Your loved one has successfully completed this task.

---
Sent by Elderly Care Reminder System
{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
            
            emails_sent = 0
            for guardian in guardians:
                if guardian.get('notify'):  # Only send if notifications are enabled
                    guardian_name = guardian.get('name', 'Guardian')
                    
                    # Send email if configured
                    if guardian.get('email'):
                        print(f"📧 Sending completion email to {guardian_name} ({guardian['email']})...")
                        success = self.send_email(
                            guardian['email'],
                            "✅ Elderly Care Update - Reminder Completed",
                            message
                        )
                        if success:
                            emails_sent += 1
                            print(f"✅ Sent completion notification to {guardian_name}")
                    else:
                        print(f"⚠️ {guardian_name} has no email configured")
                else:
                    print(f"ℹ️ Notifications disabled for {guardian.get('name', 'Guardian')}")
            
            print(f"✅ Sent {emails_sent} completion email notification(s)")
            
        except Exception as e:
            print(f"❌ Error sending completion notifications: {str(e)}")
            import traceback
            traceback.print_exc()
                    
    def send_guardian_status_report(self, guardian_id=None):
        """Send a detailed status report to one or all guardians"""
        today = datetime.now()
        today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        # Get today's statistics
        total_reminders = collection.count_documents({
            'created_at': {'$gte': today_start, '$lte': today_end}
        })
        completed = collection.count_documents({
            'created_at': {'$gte': today_start, '$lte': today_end},
            'status': 'completed'
        })
        pending = collection.count_documents({
            'created_at': {'$gte': today_start, '$lte': today_end},
            'status': 'pending'
        })
        missed = collection.count_documents({
            'created_at': {'$gte': today_start, '$lte': today_end},
            'status': 'missed'
        })
        
        # Get upcoming reminders for next 24 hours
        tomorrow = today + timedelta(days=1)
        upcoming = list(collection.find({
            'created_at': {'$gte': today, '$lt': tomorrow},
            'status': 'pending'
        }).sort('time', pymongo.ASCENDING))
        
        # Prepare the status report
        report = f"""
        📊 Daily Reminder Status Report
        {today.strftime('%B %d, %Y')}
        
        Today's Summary:
        ----------------
        Total Reminders: {total_reminders}
        ✅ Completed: {completed}
        ⏳ Pending: {pending}
        ❌ Missed: {missed}
        
        Completion Rate: {f"{(completed/total_reminders*100):.1f}%" if total_reminders > 0 else "N/A"}
        
        Upcoming Reminders (Next 24 hours):
        ----------------------------------
        """
        
        if upcoming:
            for reminder in upcoming:
                status_icon = {
                    'pending': '⏳',
                    'completed': '✅',
                    'missed': '❌'
                }.get(reminder.get('status', 'pending'), '⏳')
                
                report += f"""
                {status_icon} {reminder.get('time')} - {reminder.get('text')}
                Category: {reminder.get('category')}
                Priority: {reminder.get('priority')}
                """
        else:
            report += "\nNo upcoming reminders for the next 24 hours."
        
        report += "\n\nCategory Breakdown:\n------------------"
        
        # Add category statistics
        categories = ['Medication', 'Exercise', 'Meals', 'Appointments', 'Social', 'Other']
        for category in categories:
            cat_count = collection.count_documents({
                'created_at': {'$gte': today_start, '$lte': today_end},
                'category': category
            })
            cat_completed = collection.count_documents({
                'created_at': {'$gte': today_start, '$lte': today_end},
                'category': category,
                'status': 'completed'
            })
            if cat_count > 0:
                report += f"\n{category}: {cat_completed}/{cat_count} completed"
        
        # Send report to specified guardian or all guardians
        query = {'_id': ObjectId(guardian_id)} if guardian_id else {'notify': True}
        guardians = list(guardian_collection.find(query))
        
        for guardian in guardians:
            if guardian.get('email'):
                self.send_email(
                    guardian['email'],
                    "Daily Reminder Status Report",
                    report
                )
            
            if guardian.get('phone'):
                self.send_sms(
                    guardian['phone'],
                    report
                )

    def send_email(self, to_email, subject, message):
        """Send email notification to guardian"""
        try:
            print(f"\n{'='*60}")
            print(f"📧 EMAIL SENDING DETAILS:")
            print(f"{'='*60}")
            print(f"From: {EMAIL_CONFIG['sender_email']}")
            print(f"To: {to_email}")
            print(f"Subject: {subject}")
            print(f"SMTP Server: {EMAIL_CONFIG['smtp_server']}:{EMAIL_CONFIG['smtp_port']}")
            print(f"{'='*60}\n")
            
            # Validate email address
            if not to_email or '@' not in to_email:
                print(f"❌ Invalid email address: {to_email}")
                return False
            
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = f"{EMAIL_CONFIG['sender_name']} <{EMAIL_CONFIG['sender_email']}>"
            msg['To'] = to_email
            msg['Subject'] = subject
            msg['Date'] = datetime.now().strftime('%a, %d %b %Y %H:%M:%S %z')
            
            # Create HTML version of the message
            html_message = f"""
            <html>
                <head>
                    <style>
                        body {{
                            font-family: Arial, sans-serif;
                            line-height: 1.6;
                            color: #333;
                            background-color: #f5f5f5;
                            padding: 20px;
                        }}
                        .container {{
                            max-width: 600px;
                            margin: 0 auto;
                            background-color: white;
                            border-radius: 10px;
                            padding: 30px;
                            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                        }}
                        .header {{
                            background-color: #1976D2;
                            color: white;
                            padding: 20px;
                            border-radius: 10px 10px 0 0;
                            text-align: center;
                            margin: -30px -30px 20px -30px;
                        }}
                        .alert {{
                            background-color: #fff3cd;
                            border-left: 4px solid #ffa726;
                            padding: 15px;
                            margin: 20px 0;
                        }}
                        .content {{
                            white-space: pre-line;
                            padding: 15px;
                            background-color: #f9f9f9;
                            border-radius: 5px;
                            margin: 20px 0;
                        }}
                        .footer {{
                            text-align: center;
                            color: #777;
                            margin-top: 30px;
                            padding-top: 20px;
                            border-top: 1px solid #ddd;
                            font-size: 12px;
                        }}
                    </style>
                </head>
                <body>
                    <div class="container">
                        <div class="header">
                            <h2>🏥 Elderly Care Reminder System</h2>
                        </div>
                        <div class="alert">
                            <strong>⚠️ Important Notification</strong>
                        </div>
                        <div class="content">{message.replace(chr(10), '<br>')}</div>
                        <div class="footer">
                            <p>This is an automated notification from the Elderly Care Reminder System.</p>
                            <p>If you need to update your notification preferences, please contact your administrator.</p>
                            <p><small>Sent at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</small></p>
                        </div>
                    </div>
                </body>
            </html>
            """
            
            # Attach both plain text and HTML versions
            text_part = MIMEText(message, 'plain', 'utf-8')
            html_part = MIMEText(html_message, 'html', 'utf-8')
            msg.attach(text_part)
            msg.attach(html_part)
            
            print("📤 Connecting to SMTP server...")
            
            # Connect to SMTP server and send email
            with smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port'], timeout=30) as server:
                server.set_debuglevel(1)  # Enable debug output
                
                print("🔒 Starting TLS encryption...")
                server.starttls()  # Secure the connection
                
                print("🔑 Logging in...")
                server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
                
                print("📨 Sending message...")
                server.send_message(msg)
                
                print(f"✅ Email sent successfully to {to_email}")
            
            return True
            
        except smtplib.SMTPAuthenticationError as e:
            print(f"❌ SMTP Authentication Error: {str(e)}")
            print("⚠️ Check if:")
            print("  1. Email address is correct")
            print("  2. App password is correct (not regular password)")
            print("  3. 2-Step Verification is enabled in Gmail")
            print("  4. 'Less secure app access' is enabled (if needed)")
            return False
            
        except smtplib.SMTPException as e:
            print(f"❌ SMTP Error: {str(e)}")
            return False
            
        except Exception as e:
            print(f"❌ Failed to send email to {to_email}: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

    def send_sms(self, phone_number, message):
        # Implement SMS sending logic here
        # You would need to integrate with an SMS service like Twilio
        print(f"📱 SMS notification: {phone_number}")
        pass

    # Navigation Methods
    def show_dashboard(self):
        # Clear current content
        for widget in self.content_frame.winfo_children():
            widget.destroy()
            
        # Create dashboard layout
        dashboard_frame = tk.Frame(self.content_frame, bg=THEME['bg_primary'])
        dashboard_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Today's Overview
        overview_frame = tk.LabelFrame(dashboard_frame, text="Today's Overview", 
                                     bg=THEME['bg_secondary'], fg=THEME['text'],
                                     font=('Segoe UI', 12, 'bold'))
        overview_frame.pack(fill='x', pady=10, padx=5)
        
        # Get today's statistics
        today = datetime.now()
        today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        total_reminders = collection.count_documents({'created_at': {'$gte': today_start, '$lte': today_end}})
        completed = collection.count_documents({
            'created_at': {'$gte': today_start, '$lte': today_end},
            'status': 'completed'
        })
        pending = collection.count_documents({
            'created_at': {'$gte': today_start, '$lte': today_end},
            'status': 'pending'
        })
        
        stats = [
            ("📝 Total Reminders", total_reminders),
            ("✅ Completed", completed),
            ("⏳ Pending", pending),
            ("❗ High Priority", collection.count_documents({
                'created_at': {'$gte': today_start, '$lte': today_end},
                'priority': 'High'
            }))
        ]
        
        for i, (label, value) in enumerate(stats):
            tk.Label(
                overview_frame,
                text=f"{label}: {value}",
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=THEME['text']
            ).pack(side='left', padx=20, pady=10)
            
        # Upcoming Reminders
        upcoming_frame = tk.LabelFrame(dashboard_frame, text="Upcoming Reminders",
                                     bg=THEME['bg_secondary'], fg=THEME['text'],
                                     font=('Segoe UI', 12, 'bold'))
        upcoming_frame.pack(fill='both', expand=True, pady=10, padx=5)
        
        # Create a treeview for upcoming reminders
        upcoming_tree = ttk.Treeview(
            upcoming_frame,
            columns=("Time", "Category", "Text", "Priority"),
            show="headings",
            height=5
        )
        
        for col, width in [("Time", 100), ("Category", 120), ("Text", 300), ("Priority", 100)]:
            upcoming_tree.heading(col, text=col)
            upcoming_tree.column(col, width=width)
        
        # Get upcoming reminders
        current_time = datetime.now().strftime("%H:%M")
        upcoming = list(collection.find({
            'time': {'$gte': current_time},
            'status': 'pending'
        }).sort('time', pymongo.ASCENDING).limit(5))
        
        for reminder in upcoming:
            upcoming_tree.insert(
                '',
                'end',
                values=(
                    reminder.get('time'),
                    reminder.get('category'),
                    reminder.get('text'),
                    reminder.get('priority')
                )
            )
            
        upcoming_tree.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Quick Actions
        actions_frame = tk.LabelFrame(dashboard_frame, text="Quick Actions",
                                    bg=THEME['bg_secondary'], fg=THEME['text'],
                                    font=('Segoe UI', 12, 'bold'))
        actions_frame.pack(fill='x', pady=10, padx=5)
        
        quick_actions = [
            ("➕ New Reminder", lambda: self.show_reminders()),
            ("👥 Manage Guardians", lambda: self.show_guardians()),
            ("📊 View Statistics", lambda: self.show_statistics()),
            ("⚙️ Settings", lambda: self.show_settings())
        ]
        
        for text, command in quick_actions:
            CustomButton(
                actions_frame,
                text=text,
                bg=THEME['secondary'],
                fg='white',
                command=command
            ).pack(side='left', padx=10, pady=10)

    def show_reminders(self):
        # Clear and recreate the content area
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        self.create_reminder_form()
        self.create_reminder_list()
        self.create_calendar()
        
        # Load fresh data from database
        self.load_reminders()
        self.mark_reminder_days()

    def show_guardians(self):
        # Clear current content
        for widget in self.content_frame.winfo_children():
            widget.destroy()
            
        # Main title
        tk.Label(
            self.content_frame,
            text="👥 Guardian Management",
            font=('Segoe UI', 20, 'bold'),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).pack(pady=(20, 10))
            
        # Create main container with two columns
        main_container = tk.Frame(self.content_frame, bg=THEME['bg_primary'])
        main_container.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Left column for guardian list
        list_container = tk.Frame(main_container, bg=THEME['bg_primary'])
        list_container.pack(side='left', fill='both', expand=True, padx=(0, 10))
        
        # Guardian List
        list_frame = tk.LabelFrame(
            list_container,
            text=" 📋 Registered Guardians ",
            bg=THEME['bg_secondary'],
            fg=THEME['text'],
            font=('Segoe UI', 12, 'bold')
        )
        list_frame.pack(fill='both', expand=True)
        
        # Create treeview for guardians
        columns = ("Name", "Relationship", "Phone", "Email", "Notify")
        column_widths = {
            "Name": 150,
            "Relationship": 120,
            "Phone": 120,
            "Email": 200,
            "Notify": 60
        }
        
        guardian_tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show="headings",
            height=12,
            style="Custom.Treeview"
        )
        
        # Configure column headings and widths
        for col in columns:
            guardian_tree.heading(col, text=col, anchor='center')
            guardian_tree.column(col, width=column_widths[col], anchor='center')
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=guardian_tree.yview)
        guardian_tree.configure(yscrollcommand=scrollbar.set)
        
        guardian_tree.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        scrollbar.pack(side="right", fill="y")
        
        # Load guardians with alternating row colors
        guardians = list(guardian_collection.find())
        for i, guardian in enumerate(guardians):
            tag = 'even' if i % 2 == 0 else 'odd'
            guardian_tree.insert(
                '',
                'end',
                values=(
                    guardian.get('name', ''),
                    guardian.get('relationship', ''),
                    guardian.get('phone', ''),
                    guardian.get('email', ''),
                    '✓' if guardian.get('notify', True) else '×'
                ),
                tags=(tag,)
            )
        
        # Configure row colors
        guardian_tree.tag_configure('odd', background='#f5f5f5')
        guardian_tree.tag_configure('even', background='white')
        
        # Bind selection event to populate form
        def on_guardian_select(event):
            selected = guardian_tree.selection()
            if selected:
                item = guardian_tree.item(selected[0])
                values = item['values']
                # Populate form fields with selected guardian's data
                if hasattr(self, 'guardian_entries'):
                    self.guardian_entries['name'].delete(0, tk.END)
                    self.guardian_entries['name'].insert(0, values[0])
                    
                    self.guardian_entries['relationship'].delete(0, tk.END)
                    self.guardian_entries['relationship'].insert(0, values[1])
                    
                    self.guardian_entries['phone'].delete(0, tk.END)
                    self.guardian_entries['phone'].insert(0, values[2])
                    
                    self.guardian_entries['email'].delete(0, tk.END)
                    self.guardian_entries['email'].insert(0, values[3])
                    
                    # Set notify checkbox
                    self.notify_var.set(values[4] == '✓')
        
        guardian_tree.bind('<<TreeviewSelect>>', on_guardian_select)
        
        # Right column for add/edit form
        form_container = tk.Frame(main_container, bg=THEME['bg_primary'], width=400)
        form_container.pack(side='right', fill='y', padx=(10, 0))
        form_container.pack_propagate(False)
        
        # Add Guardian Form
        form_frame = tk.LabelFrame(
            form_container,
            text=" ➕ Add/Edit Guardian ",
            bg=THEME['bg_secondary'],
            fg=THEME['text'],
            font=('Segoe UI', 12, 'bold')
        )
        form_frame.pack(fill='both', expand=True)
        
        # Inner padding frame
        form_padding = tk.Frame(form_frame, bg=THEME['bg_secondary'], padx=20, pady=15)
        form_padding.pack(fill='both', expand=True)
        
        # Form fields with icons
        fields = [
            ("👤 Name:", "name"),
            ("👥 Relationship:", "relationship"),
            ("📱 Phone:", "phone"),
            ("📧 Email:", "email")
        ]
        
        self.guardian_entries = {}
        for i, (label, field) in enumerate(fields):
            # Label frame
            label_frame = tk.Frame(form_padding, bg=THEME['bg_secondary'])
            label_frame.pack(fill='x', pady=(10 if i > 0 else 0))
            
            tk.Label(
                label_frame,
                text=label,
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=THEME['text']
            ).pack(anchor='w')
            
            # Entry with border
            entry_frame = tk.Frame(
                form_padding,
                bg=THEME['primary'],
                padx=1,
                pady=1
            )
            entry_frame.pack(fill='x')
            
            entry = tk.Entry(
                entry_frame,
                font=('Segoe UI', 11),
                bg='white',
                relief='flat'
            )
            entry.pack(fill='x', ipady=5)
            self.guardian_entries[field] = entry
        
        # Notify checkbox in its own frame
        notify_frame = tk.Frame(form_padding, bg=THEME['bg_secondary'])
        notify_frame.pack(fill='x', pady=15)
        
        self.notify_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            notify_frame,
            text="🔔 Send notifications to this guardian",
            variable=self.notify_var,
            font=('Segoe UI', 11),
            bg=THEME['bg_secondary'],
            fg=THEME['text']
        ).pack(anchor='w')
        
        # Buttons in their own frame with better spacing
        btn_frame = tk.Frame(form_padding, bg=THEME['bg_secondary'])
        btn_frame.pack(fill='x', pady=(20, 10))
        
        button_configs = [
            ("Add Guardian", THEME['primary'], lambda: self.add_guardian(guardian_tree)),
            ("Update Selected", THEME['secondary'], lambda: self.update_guardian(guardian_tree)),
            ("Delete Selected", THEME['error'], lambda: self.delete_guardian(guardian_tree)),
            ("📧 Send Test Email", THEME['warning'], lambda: self.send_test_email_to_selected(guardian_tree))
        ]
        
        for text, color, command in button_configs:
            btn = CustomButton(
                btn_frame,
                text=text,
                bg=color,
                fg='white',
                command=command,
                font=('Segoe UI', 11, 'bold')
            )
            btn.pack(fill='x', pady=5)

    def show_statistics(self):
        # Clear current content
        for widget in self.content_frame.winfo_children():
            widget.destroy()
            
        stats_frame = tk.Frame(self.content_frame, bg=THEME['bg_primary'])
        stats_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Overall Statistics
        overall_frame = tk.LabelFrame(stats_frame, text="Overall Statistics",
                                    bg=THEME['bg_secondary'], fg=THEME['text'],
                                    font=('Segoe UI', 12, 'bold'))
        overall_frame.pack(fill='x', pady=10)
        
        # Calculate statistics
        total_reminders = collection.count_documents({})
        completed = collection.count_documents({'status': 'completed'})
        pending = collection.count_documents({'status': 'pending'})
        missed = collection.count_documents({'status': 'missed'})
        
        stats = [
            ("📊 Total Reminders", total_reminders),
            ("✅ Completed", completed),
            ("⏳ Pending", pending),
            ("❌ Missed", missed),
            ("⭐ Completion Rate", f"{(completed/total_reminders*100):.1f}%" if total_reminders > 0 else "N/A")
        ]
        
        for i, (label, value) in enumerate(stats):
            tk.Label(
                overall_frame,
                text=f"{label}:",
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=THEME['text']
            ).grid(row=i//3, column=(i%3)*2, padx=10, pady=5, sticky='e')
            
            tk.Label(
                overall_frame,
                text=str(value),
                font=('Segoe UI', 11, 'bold'),
                bg=THEME['bg_secondary'],
                fg=THEME['primary']
            ).grid(row=i//3, column=(i%3)*2+1, padx=10, pady=5, sticky='w')
        
        # Category Statistics
        category_frame = tk.LabelFrame(stats_frame, text="Category Breakdown",
                                     bg=THEME['bg_secondary'], fg=THEME['text'],
                                     font=('Segoe UI', 12, 'bold'))
        category_frame.pack(fill='x', pady=10)
        
        # Get category statistics
        categories = ['Medication', 'Exercise', 'Meals', 'Appointments', 'Social', 'Other']
        for i, category in enumerate(categories):
            count = collection.count_documents({'category': category})
            completed = collection.count_documents({'category': category, 'status': 'completed'})
            
            tk.Label(
                category_frame,
                text=f"{category}:",
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=THEME['text']
            ).grid(row=i//3, column=(i%3)*2, padx=10, pady=5, sticky='e')
            
            tk.Label(
                category_frame,
                text=f"{count} ({completed} completed)",
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=THEME['primary']
            ).grid(row=i//3, column=(i%3)*2+1, padx=10, pady=5, sticky='w')
        
        # Priority Statistics
        priority_frame = tk.LabelFrame(stats_frame, text="Priority Distribution",
                                     bg=THEME['bg_secondary'], fg=THEME['text'],
                                     font=('Segoe UI', 12, 'bold'))
        priority_frame.pack(fill='x', pady=10)
        
        priorities = ['High', 'Normal', 'Low']
        for i, priority in enumerate(priorities):
            count = collection.count_documents({'priority': priority})
            completed = collection.count_documents({'priority': priority, 'status': 'completed'})
            
            color = THEME['error'] if priority == 'High' else THEME['warning'] if priority == 'Normal' else THEME['success']
            
            tk.Label(
                priority_frame,
                text=f"{priority} Priority:",
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=color
            ).grid(row=0, column=i*2, padx=10, pady=5, sticky='e')
            
            tk.Label(
                priority_frame,
                text=f"{count} ({completed} completed)",
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=color
            ).grid(row=0, column=i*2+1, padx=10, pady=5, sticky='w')
        
        # Export Button
        CustomButton(
            stats_frame,
            text="📊 Export Statistics",
            bg=THEME['primary'],
            fg='white',
            command=self.export_statistics
        ).pack(pady=10)

    def show_settings(self):
        # Clear current content
        for widget in self.content_frame.winfo_children():
            widget.destroy()
            
        settings_frame = tk.Frame(self.content_frame, bg=THEME['bg_primary'])
        settings_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Notification Settings
        notif_frame = tk.LabelFrame(settings_frame, text="Notification Settings",
                                  bg=THEME['bg_secondary'], fg=THEME['text'],
                                  font=('Segoe UI', 12, 'bold'))
        notif_frame.pack(fill='x', pady=10)
        
        # Voice Settings
        self.voice_enabled = tk.BooleanVar(value=True)
        tk.Checkbutton(
            notif_frame,
            text="Enable Voice Alerts",
            variable=self.voice_enabled,
            font=('Segoe UI', 11),
            bg=THEME['bg_secondary'],
            fg=THEME['text']
        ).pack(padx=10, pady=5, anchor='w')
        
        # Voice Speed
        tk.Label(
            notif_frame,
            text="Voice Speed:",
            font=('Segoe UI', 11),
            bg=THEME['bg_secondary'],
            fg=THEME['text']
        ).pack(padx=10, pady=5, anchor='w')
        
        self.voice_speed = tk.Scale(
            notif_frame,
            from_=100,
            to=200,
            orient='horizontal',
            length=200,
            bg=THEME['bg_secondary'],
            highlightthickness=0
        )
        self.voice_speed.set(150)
        self.voice_speed.pack(padx=10, pady=5)
        
        # Sound Settings
        self.sound_enabled = tk.BooleanVar(value=True)
        tk.Checkbutton(
            notif_frame,
            text="Enable Sound Alerts",
            variable=self.sound_enabled,
            font=('Segoe UI', 11),
            bg=THEME['bg_secondary'],
            fg=THEME['text']
        ).pack(padx=10, pady=5, anchor='w')
        
        # Display Settings
        display_frame = tk.LabelFrame(settings_frame, text="Display Settings",
                                    bg=THEME['bg_secondary'], fg=THEME['text'],
                                    font=('Segoe UI', 12, 'bold'))
        display_frame.pack(fill='x', pady=10)
        
        # Font Size
        tk.Label(
            display_frame,
            text="Font Size:",
            font=('Segoe UI', 11),
            bg=THEME['bg_secondary'],
            fg=THEME['text']
        ).pack(padx=10, pady=5, anchor='w')
        
        self.font_size = ttk.Combobox(
            display_frame,
            values=["Small", "Medium", "Large"],
            state='readonly',
            font=('Segoe UI', 11),
            width=20
        )
        self.font_size.set("Medium")
        self.font_size.pack(padx=10, pady=5)
        
        # Theme Selection
        tk.Label(
            display_frame,
            text="Color Theme:",
            font=('Segoe UI', 11),
            bg=THEME['bg_secondary'],
            fg=THEME['text']
        ).pack(padx=10, pady=5, anchor='w')
        
        self.theme_var = tk.StringVar(value="Light Blue")
        themes = ["Light Blue", "Dark", "Light", "High Contrast"]
        for theme in themes:
            tk.Radiobutton(
                display_frame,
                text=theme,
                variable=self.theme_var,
                value=theme,
                font=('Segoe UI', 11),
                bg=THEME['bg_secondary'],
                fg=THEME['text']
            ).pack(padx=10, pady=2, anchor='w')
        
        # Backup Settings
        backup_frame = tk.LabelFrame(settings_frame, text="Backup & Data",
                                   bg=THEME['bg_secondary'], fg=THEME['text'],
                                   font=('Segoe UI', 12, 'bold'))
        backup_frame.pack(fill='x', pady=10)
        
        backup_buttons = [
            ("💾 Backup Data", self.backup_data),
            ("📂 Restore Backup", self.restore_backup),
            ("📥 Export Reminders", self.export_reminders),
            ("🗑️ Clear All Data", self.clear_data)
        ]
        
        for text, command in backup_buttons:
            CustomButton(
                backup_frame,
                text=text,
                bg=THEME['secondary'],
                fg='white',
                command=command
            ).pack(padx=10, pady=5, fill='x')
        
        # Save Button
        CustomButton(
            settings_frame,
            text="💾 Save Settings",
            bg=THEME['primary'],
            fg='white',
            command=self.save_settings
        ).pack(pady=10)

    def save_settings(self):
        # Implement settings save logic
        engine.setProperty('rate', self.voice_speed.get())
        messagebox.showinfo("Success", "Settings saved successfully!")
        
    def backup_data(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")]
        )
        if filename:
            data = {
                'reminders': list(collection.find()),
                'guardians': list(guardian_collection.find())
            }
            with open(filename, 'w') as f:
                json.dump(data, f, default=str)
            messagebox.showinfo("Success", "Data backed up successfully!")
            
    def restore_backup(self):
        filename = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json")]
        )
        if filename:
            try:
                with open(filename, 'r') as f:
                    data = json.load(f)
                collection.delete_many({})
                guardian_collection.delete_many({})
                if data.get('reminders'):
                    collection.insert_many(data['reminders'])
                if data.get('guardians'):
                    guardian_collection.insert_many(data['guardians'])
                self.load_reminders()
                messagebox.showinfo("Success", "Data restored successfully!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to restore backup: {str(e)}")
                
    def export_reminders(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if filename:
            reminders = list(collection.find())
            with open(filename, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['Text', 'Time', 'Category', 'Priority', 'Status'])
                for reminder in reminders:
                    writer.writerow([
                        reminder.get('text', ''),
                        reminder.get('time', ''),
                        reminder.get('category', ''),
                        reminder.get('priority', ''),
                        reminder.get('status', '')
                    ])
            messagebox.showinfo("Success", "Reminders exported successfully!")
            
    def clear_data(self):
        if messagebox.askyesno("Confirm", "Are you sure you want to clear all data? This cannot be undone!"):
            collection.delete_many({})
            guardian_collection.delete_many({})
            self.load_reminders()
            messagebox.showinfo("Success", "All data cleared successfully!")

    def add_guardian(self, tree):
        data = {
            'name': self.guardian_entries['name'].get().strip(),
            'relationship': self.guardian_entries['relationship'].get().strip(),
            'phone': self.guardian_entries['phone'].get().strip(),
            'email': self.guardian_entries['email'].get().strip(),
            'notify': self.notify_var.get()
        }
        
        if not data['name']:
            messagebox.showwarning("Input Error", "Please enter guardian name!")
            return
            
        guardian_collection.insert_one(data)
        tree.insert('', 'end', values=(
            data['name'],
            data['relationship'],
            data['phone'],
            data['email'],
            '✓' if data['notify'] else '×'
        ))
        
        # Clear form
        for entry in self.guardian_entries.values():
            entry.delete(0, tk.END)
            
    def update_guardian(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Selection Error", "Please select a guardian to update!")
            return
            
        item = tree.item(selected[0])
        old_name = item['values'][0]
        
        data = {
            'name': self.guardian_entries['name'].get().strip(),
            'relationship': self.guardian_entries['relationship'].get().strip(),
            'phone': self.guardian_entries['phone'].get().strip(),
            'email': self.guardian_entries['email'].get().strip(),
            'notify': self.notify_var.get()
        }
        
        if not data['name']:
            messagebox.showwarning("Input Error", "Please enter guardian name!")
            return
            
        guardian_collection.update_one(
            {'name': old_name},
            {'$set': data}
        )
        
        tree.item(selected[0], values=(
            data['name'],
            data['relationship'],
            data['phone'],
            data['email'],
            '✓' if data['notify'] else '×'
        ))
        
    def delete_guardian(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Selection Error", "Please select a guardian to delete!")
            return
            
        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this guardian?"):
            item = tree.item(selected[0])
            name = item['values'][0]
            guardian_collection.delete_one({'name': name})
            tree.delete(selected[0])

    def send_test_email_to_selected(self, tree):
        """Send a test email to the selected guardian"""
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Selection Error", "Please select a guardian to send test email!")
            return
        
        item = tree.item(selected[0])
        values = item['values']
        
        # Get guardian info (Name, Relationship, Phone, Email, Notify)
        guardian_name = values[0] if len(values) > 0 else "Unknown"
        guardian_relationship = values[1] if len(values) > 1 else ""
        guardian_phone = values[2] if len(values) > 2 else ""
        guardian_email = values[3] if len(values) > 3 else ""
        
        print(f"\n📋 Selected Guardian Info:")
        print(f"   Name: {guardian_name}")
        print(f"   Email: {guardian_email}")
        print(f"   Phone: {guardian_phone}")
        
        # Validate email address
        if not guardian_email or guardian_email == "N/A" or '@' not in str(guardian_email):
            messagebox.showerror(
                "Invalid Email Address", 
                f"Guardian '{guardian_name}' does not have a valid email address.\n\n"
                f"Current email: {guardian_email}\n\n"
                "Please:\n"
                "1. Select this guardian\n"
                "2. Enter a valid email address in the Email field (e.g., user@example.com)\n"
                "3. Click 'Update Selected' to save\n"
                "4. Try sending test email again"
            )
            return
        
        # Show loading message
        loading_window = tk.Toplevel(self.root)
        loading_window.title("Sending Email...")
        loading_window.geometry("400x120")
        loading_window.configure(bg=THEME['bg_primary'])
        
        tk.Label(
            loading_window,
            text=f"📧 Sending test email to:",
            font=('Segoe UI', 11, 'bold'),
            bg=THEME['bg_primary'],
            fg=THEME['text']
        ).pack(pady=(20, 5))
        
        tk.Label(
            loading_window,
            text=f"{guardian_name} ({guardian_email})",
            font=('Segoe UI', 10),
            bg=THEME['bg_primary'],
            fg=THEME['text_light']
        ).pack()
        
        tk.Label(
            loading_window,
            text="Please wait...",
            font=('Segoe UI', 9, 'italic'),
            bg=THEME['bg_primary'],
            fg=THEME['text_light']
        ).pack(pady=(5, 20))
        
        loading_window.update()
        
        # Create test email message
        test_message = f"""
        🧪 Test Email from Elderly Care Reminder System
        
        Hello {guardian_name},
        
        This is a test email to verify that the notification system is working correctly.
        
        If you received this email, it means:
        ✅ Your email address is correctly configured
        ✅ The reminder system can successfully send notifications
        ✅ You will receive alerts when high-priority reminders occur
        
        System Information:
        -------------------
        Email Sender: {EMAIL_CONFIG['sender_email']}
        SMTP Server: {EMAIL_CONFIG['smtp_server']}
        Date/Time: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}
        
        You will receive real notifications when:
        • High-priority reminders are triggered
        • Daily status reports are generated (9:00 PM)
        • Emergency alerts are issued
        
        Thank you for being a guardian!
        
        ---
        Elderly Care Reminder System
        """
        
        # Send the email
        success = self.send_email(
            guardian_email,
            "🧪 Test Email - Elderly Care Reminder System",
            test_message
        )
        
        loading_window.destroy()
        
        if success:
            messagebox.showinfo(
                "✅ Email Sent Successfully!",
                f"Test email has been sent to:\n\n"
                f"Name: {guardian_name}\n"
                f"Email: {guardian_email}\n\n"
                f"Please check their inbox (and spam folder)!"
            )
        else:
            messagebox.showerror(
                "❌ Email Failed",
                f"Failed to send test email to:\n{guardian_email}\n\n"
                "Possible issues:\n"
                "• Invalid email address format\n"
                "• No internet connection\n"
                "• Email credentials incorrect\n"
                "• Firewall blocking SMTP (port 587)\n\n"
                "Check the console/terminal for detailed error messages."
            )

    def export_statistics(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if filename:
            stats = []
            # Overall statistics
            total = collection.count_documents({})
            completed = collection.count_documents({'status': 'completed'})
            stats.append(['Overall Statistics', ''])
            stats.append(['Total Reminders', total])
            stats.append(['Completed', completed])
            stats.append(['Completion Rate', f"{(completed/total*100):.1f}%" if total > 0 else "N/A"])
            stats.append([])
            
            # Category breakdown
            stats.append(['Category Statistics', ''])
            for category in ['Medication', 'Exercise', 'Meals', 'Appointments', 'Social', 'Other']:
                count = collection.count_documents({'category': category})
                completed = collection.count_documents({'category': category, 'status': 'completed'})
                stats.append([category, f"{count} ({completed} completed)"])
            stats.append([])
            
            # Priority statistics
            stats.append(['Priority Statistics', ''])
            for priority in ['High', 'Normal', 'Low']:
                count = collection.count_documents({'priority': priority})
                completed = collection.count_documents({'priority': priority, 'status': 'completed'})
                stats.append([priority, f"{count} ({completed} completed)"])
                
            with open(filename, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(stats)
            
            messagebox.showinfo("Success", "Statistics exported successfully!")

    # Calendar Methods
    def prev_month(self):
        current_date = datetime.strptime(self.cal.get_date(), "%m/%d/%y")
        first_day = current_date.replace(day=1)
        prev_month = first_day - timedelta(days=1)
        self.cal.set_date(prev_month.strftime("%m/%d/%y"))
        self.update_calendar_label()
        self.mark_reminder_days()

    def next_month(self):
        current_date = datetime.strptime(self.cal.get_date(), "%m/%d/%y")
        last_day = current_date.replace(day=28)
        while last_day.month == current_date.month:
            last_day += timedelta(days=1)
        self.cal.set_date(last_day.strftime("%m/%d/%y"))
        self.update_calendar_label()
        self.mark_reminder_days()

    def update_calendar_label(self):
        current_date = self.cal.datetime.strptime(self.cal.get_date(), "%m/%d/%y")
        self.cal_label.config(text=current_date.strftime("%B %Y"))

    def mark_reminder_days(self):
        # Get current date from calendar
        try:
            current_date = datetime.strptime(self.cal.get_date(), "%m/%d/%y")
        except ValueError:
            current_date = datetime.strptime(self.cal.get_date(), "%m/%d/%Y")
            
        # Get current month's reminders
        start_date = current_date.replace(day=1)
        if start_date.month == 12:
            end_date = start_date.replace(year=start_date.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            end_date = start_date.replace(month=start_date.month + 1, day=1) - timedelta(days=1)

        # Query reminders for the current month
        month_reminders = collection.find({
            'created_at': {
                '$gte': datetime.combine(start_date, datetime.min.time()),
                '$lte': datetime.combine(end_date, datetime.max.time())
            }
        })

        # Mark days with reminders
        reminder_days = set()
        priority_days = set()
        for reminder in month_reminders:
            reminder_date = reminder['created_at'].date()
            if reminder.get('priority') == 'High':
                priority_days.add(reminder_date.day)
            else:
                reminder_days.add(reminder_date.day)

        # Clear any existing tags
        self.cal.tag_config('reminder', background=THEME['secondary'], foreground='white')
        self.cal.tag_config('priority', background=THEME['error'], foreground='white')

        # Mark days with different colors using tags
        for day in reminder_days:
            if isinstance(day, int) and 1 <= day <= 31:
                self.cal.calevent_create(current_date.replace(day=day), 'reminder', 'Normal Reminder')
                
        for day in priority_days:
            if isinstance(day, int) and 1 <= day <= 31:
                self.cal.calevent_create(current_date.replace(day=day), 'priority', 'High Priority')

    def on_date_select(self, event=None):
        selected_date = self.cal.get_date()
        try:
            selected_date = datetime.strptime(selected_date, "%m/%d/%y").date()
        except ValueError:
            selected_date = datetime.strptime(selected_date, "%m/%d/%Y").date()

        # Update reminder list to show only selected date's reminders
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        day_start = datetime.combine(selected_date, datetime.min.time())
        day_end = datetime.combine(selected_date, datetime.max.time())
        
        reminders = list(collection.find({
            'created_at': {
                '$gte': day_start,
                '$lte': day_end
            }
        }).sort('time', pymongo.ASCENDING))

        if not reminders:
            # Show "No reminders" message
            self.tree.insert(
                '',
                'end',
                values=("", "No reminders for this date", "", "", "")
            )
        else:
            for reminder in reminders:
                status_icon = {
                    'pending': '⏳',
                    'completed': '✅',
                    'missed': '❌'
                }.get(reminder.get('status', 'pending'), '⏳')
                
                self.tree.insert(
                    '',
                    'end',
                    values=(
                        reminder.get('category', 'General'),
                        reminder.get('text', ''),
                        reminder.get('time', ''),
                        reminder.get('priority', 'Normal'),
                        f"{status_icon} {reminder.get('status', 'pending').title()}"
                    ),
                    tags=(reminder.get('status', 'pending'),)
                )

        # Add "Add Reminder for Selected Date" button
        for widget in self.content_frame.winfo_children():
            if isinstance(widget, tk.Button) and widget.cget('text') == "Add Reminder for Selected Date":
                widget.destroy()

        CustomButton(
            self.content_frame,
            text="Add Reminder for Selected Date",
            bg=THEME['primary'],
            fg='white',
            command=lambda: self.add_reminder_for_date(selected_date)
        ).pack(pady=5)

    def add_reminder_for_date(self, selected_date):
        # Pre-fill the form with selected date
        self.reminder_entry.focus()
        current_time = datetime.now().strftime("%H:00")
        self.time_entry.delete(0, tk.END)
        self.time_entry.insert(0, current_time)
        
        # Show info message
        messagebox.showinfo(
            "Add Reminder",
            f"Adding reminder for {selected_date.strftime('%B %d, %Y')}\nPlease fill in the reminder details."
        )

# Helper Methods
    def mark_complete(self, text):
        # Get the reminder before updating
        reminder = collection.find_one({'text': text})
        
        # Update status to completed
        collection.update_one(
            {'text': text},
            {'$set': {'status': 'completed'}}
        )
        
        # Notify guardians if it's a high-priority reminder
        if reminder and reminder.get('priority') == 'High':
            print(f"📧 Sending completion notification for high-priority reminder: {text}")
            self.send_completion_notification(reminder)
        
        self.load_reminders()
        self.mark_reminder_days()

    def snooze_reminder(self, text, notif=None):
        minutes = simpledialog.askinteger(
            "Snooze",
            "Snooze for how many minutes?",
            minvalue=5,
            maxvalue=60,
            initialvalue=15
        )
        
        if minutes:
            reminder = collection.find_one({'text': text})
            if reminder:
                current_time = datetime.strptime(reminder['time'], "%H:%M")
                new_time = (current_time + timedelta(minutes=minutes)).strftime("%H:%M")
                
                collection.update_one(
                    {'text': text},
                    {'$set': {'time': new_time}}
                )
                
                self.load_reminders()
                if notif:
                    notif.destroy()
                messagebox.showinfo("Snoozed", f"Reminder snoozed for {minutes} minutes")

    def quick_add_reminder(self, category):
        self.category_var.set(category)
        self.reminder_entry.focus()

    def search_reminders(self):
        search_text = simpledialog.askstring("Search", "Enter search text:")
        if search_text:
            for item in self.tree.get_children():
                self.tree.delete(item)
            
            reminders = list(collection.find({
                'text': {'$regex': search_text, '$options': 'i'}
            }).sort('time', pymongo.ASCENDING))
            
            for reminder in reminders:
                self.tree.insert(
                    '',
                    'end',
                    values=(
                        reminder.get('category', 'General'),
                        reminder.get('text', ''),
                        reminder.get('time', ''),
                        reminder.get('priority', 'Normal'),
                        reminder.get('status', 'pending').title()
                    ),
                    tags=(reminder.get('status', 'pending'),)
                )

    def contact_guardian(self):
        guardians = list(guardian_collection.find())
        if not guardians:
            messagebox.showinfo("No Guardians", "No guardians are currently registered.")
            return
            
        guardian_list = "\n".join([
            f"{g['name']}: {g.get('phone', 'No phone')} / {g.get('email', 'No email')}"
            for g in guardians
        ])
        
        messagebox.showinfo("Guardian Contacts", guardian_list)

if __name__ == "__main__":
    try:
        root = tk.Tk()
        app = ReminderApp(root)
        root.mainloop()
    except Exception as e:
        messagebox.showerror("Error", f"An error occurred: {str(e)}")
        raise