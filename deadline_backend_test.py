import requests
import sys
from datetime import datetime, timedelta
import json

class DeadlineAPITester:
    def __init__(self, base_url="https://organizeplus-10.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.created_task_ids = []

    def run_test(self, name, method, endpoint, expected_status, data=None, params=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    return True, response.json()
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    print(f"Response: {response.text}")
                except:
                    pass
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def create_test_task(self, title, due_date_offset_hours=None, difficulty="middle", status="pending"):
        """Create a test task with optional due date"""
        task_data = {
            "title": title,
            "description": f"Test task for deadline testing - {title}",
            "difficulty": difficulty,
            "priority": "B",
            "time_estimate": "medium_time",
            "status": status
        }
        
        if due_date_offset_hours is not None:
            due_date = datetime.utcnow() + timedelta(hours=due_date_offset_hours)
            task_data["due_date"] = due_date.isoformat()
        
        success, response = self.run_test(
            f"Create Task: {title}",
            "POST",
            "tasks",
            200,
            data=task_data
        )
        
        if success and 'id' in response:
            self.created_task_ids.append(response['id'])
            return response['id'], response
        return None, {}

    def test_deadline_summary(self):
        """Test deadline summary endpoint"""
        success, response = self.run_test(
            "Deadline Summary",
            "GET",
            "tasks/deadlines/summary",
            200
        )
        
        if success:
            required_fields = ['overdue', 'due_today', 'due_soon', 'safe', 'no_deadline', 'total_with_deadlines']
            for field in required_fields:
                if field not in response:
                    print(f"❌ Missing field in summary: {field}")
                    return False
            print(f"📊 Summary: {response}")
            return True
        return False

    def test_overdue_tasks(self):
        """Test overdue tasks endpoint"""
        success, response = self.run_test(
            "Overdue Tasks",
            "GET",
            "tasks/deadlines/overdue",
            200
        )
        
        if success:
            print(f"📋 Found {len(response)} overdue tasks")
            return True
        return False

    def test_due_today_tasks(self):
        """Test due today tasks endpoint"""
        success, response = self.run_test(
            "Due Today Tasks",
            "GET",
            "tasks/deadlines/due-today",
            200
        )
        
        if success:
            print(f"📋 Found {len(response)} tasks due today")
            return True
        return False

    def test_due_soon_tasks(self):
        """Test due soon tasks endpoint"""
        success, response = self.run_test(
            "Due Soon Tasks",
            "GET",
            "tasks/deadlines/due-soon",
            200
        )
        
        if success:
            print(f"📋 Found {len(response)} tasks due soon")
            return True
        return False

    def test_deadline_filtering(self):
        """Test deadline status filtering in main tasks endpoint"""
        deadline_statuses = ['overdue', 'due_today', 'due_soon', 'safe', 'no_deadline']
        
        for status in deadline_statuses:
            success, response = self.run_test(
                f"Filter Tasks by Deadline Status: {status}",
                "GET",
                "tasks",
                200,
                params={'deadline_status': status}
            )
            
            if success:
                print(f"📋 Found {len(response)} tasks with deadline status: {status}")
            else:
                return False
        
        return True

    def test_deadline_sorting(self):
        """Test sorting tasks by deadline urgency"""
        success, response = self.run_test(
            "Sort Tasks by Deadline",
            "GET",
            "tasks",
            200,
            params={'sort_by_deadline': True}
        )
        
        if success:
            print(f"📋 Retrieved {len(response)} tasks sorted by deadline urgency")
            return True
        return False

    def test_deadline_status_calculation(self):
        """Test deadline status calculation by creating tasks with different due dates"""
        print("\n🧪 Testing Deadline Status Calculation...")
        
        # Create tasks with different deadline scenarios
        test_scenarios = [
            ("Overdue Task", -25),  # 25 hours ago (overdue)
            ("Due Today Task", 12),  # 12 hours from now (due today)
            ("Due Soon Task", 36),   # 36 hours from now (due soon)
            ("Safe Task", 120),      # 5 days from now (safe)
            ("No Deadline Task", None)  # No due date
        ]
        
        created_tasks = []
        
        for title, hours_offset in test_scenarios:
            task_id, task_data = self.create_test_task(title, hours_offset)
            if task_id:
                created_tasks.append((task_id, title, hours_offset))
        
        if len(created_tasks) != len(test_scenarios):
            print("❌ Failed to create all test tasks")
            return False
        
        # Test that tasks appear in correct deadline categories
        print("\n🔍 Verifying tasks appear in correct deadline categories...")
        
        # Check overdue tasks
        success, overdue_tasks = self.run_test(
            "Verify Overdue Task",
            "GET",
            "tasks/deadlines/overdue",
            200
        )
        
        if success:
            overdue_titles = [task['title'] for task in overdue_tasks]
            if "Overdue Task" in overdue_titles:
                print("✅ Overdue task correctly categorized")
            else:
                print("❌ Overdue task not found in overdue category")
        
        # Check due today tasks
        success, due_today_tasks = self.run_test(
            "Verify Due Today Task",
            "GET",
            "tasks/deadlines/due-today",
            200
        )
        
        if success:
            due_today_titles = [task['title'] for task in due_today_tasks]
            if "Due Today Task" in due_today_titles:
                print("✅ Due today task correctly categorized")
            else:
                print("❌ Due today task not found in due today category")
        
        # Check due soon tasks (includes both due_today and due_soon)
        success, due_soon_tasks = self.run_test(
            "Verify Due Soon Tasks",
            "GET",
            "tasks/deadlines/due-soon",
            200
        )
        
        if success:
            due_soon_titles = [task['title'] for task in due_soon_tasks]
            expected_tasks = ["Due Today Task", "Due Soon Task"]
            found_tasks = [title for title in expected_tasks if title in due_soon_titles]
            print(f"✅ Found {len(found_tasks)}/2 expected tasks in due soon category")
        
        return True

    def test_complete_stats_with_deadlines(self):
        """Test complete stats endpoint includes deadline information"""
        success, response = self.run_test(
            "Complete Stats with Deadlines",
            "GET",
            "stats/complete",
            200
        )
        
        if success:
            required_sections = ['tasks', 'categories', 'piggy_bank']
            for section in required_sections:
                if section not in response:
                    print(f"❌ Missing section in complete stats: {section}")
                    return False
            print("✅ Complete stats endpoint working with all sections")
            return True
        return False

    def cleanup_test_tasks(self):
        """Clean up created test tasks"""
        print(f"\n🧹 Cleaning up {len(self.created_task_ids)} test tasks...")
        
        for task_id in self.created_task_ids:
            success, _ = self.run_test(
                f"Delete Test Task {task_id[:8]}...",
                "DELETE",
                f"tasks/{task_id}",
                200
            )
            if not success:
                print(f"⚠️ Failed to delete task {task_id}")

def main():
    print("🚀 Starting Deadline Functionality Backend Testing...")
    print("=" * 60)
    
    tester = DeadlineAPITester()
    
    try:
        # Test basic deadline endpoints
        print("\n📋 Testing Basic Deadline Endpoints...")
        tester.test_deadline_summary()
        tester.test_overdue_tasks()
        tester.test_due_today_tasks()
        tester.test_due_soon_tasks()
        
        # Test deadline filtering and sorting
        print("\n🔍 Testing Deadline Filtering and Sorting...")
        tester.test_deadline_filtering()
        tester.test_deadline_sorting()
        
        # Test deadline status calculation with real tasks
        print("\n🧪 Testing Deadline Status Calculation...")
        tester.test_deadline_status_calculation()
        
        # Test complete stats integration
        print("\n📊 Testing Stats Integration...")
        tester.test_complete_stats_with_deadlines()
        
    finally:
        # Always cleanup test tasks
        tester.cleanup_test_tasks()
    
    # Print final results
    print("\n" + "=" * 60)
    print(f"📊 DEADLINE BACKEND TESTING RESULTS:")
    print(f"Tests Run: {tester.tests_run}")
    print(f"Tests Passed: {tester.tests_passed}")
    print(f"Success Rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All deadline backend tests passed!")
        return 0
    else:
        print("❌ Some deadline backend tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())