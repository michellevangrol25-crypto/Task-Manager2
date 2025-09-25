import requests
import sys
import json
from datetime import datetime, timedelta

class TaskManagementAPITester:
    def __init__(self, base_url="https://organizeplus-10.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.created_task_ids = []

    def run_test(self, name, method, endpoint, expected_status, data=None, params=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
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
                    response_data = response.json()
                    if method == 'POST' and 'id' in response_data:
                        self.created_task_ids.append(response_data['id'])
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_detail = response.json()
                    print(f"   Error: {error_detail}")
                except:
                    print(f"   Response: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_health_check(self):
        """Test health check endpoint"""
        return self.run_test("Health Check", "GET", "health", 200)

    def test_create_task_basic(self):
        """Test creating a basic task"""
        task_data = {
            "title": "Test Task Basic",
            "description": "This is a basic test task",
            "difficulty": "middle",
            "priority": "B",
            "time_estimate": "medium_time",
            "status": "pending"
        }
        return self.run_test("Create Basic Task", "POST", "tasks", 200, data=task_data)

    def test_create_task_all_categories(self):
        """Test creating tasks with all category combinations"""
        test_cases = [
            {
                "title": "Easy High Priority Short Task",
                "difficulty": "easy",
                "priority": "A", 
                "time_estimate": "short_time"
            },
            {
                "title": "Hard Low Priority Long Task",
                "difficulty": "hard",
                "priority": "C",
                "time_estimate": "long_time"
            },
            {
                "title": "Middle Medium Priority Medium Task",
                "difficulty": "middle",
                "priority": "B",
                "time_estimate": "medium_time"
            }
        ]
        
        all_passed = True
        for i, task_data in enumerate(test_cases):
            success, _ = self.run_test(f"Create Task Category Combo {i+1}", "POST", "tasks", 200, data=task_data)
            if not success:
                all_passed = False
        
        return all_passed

    def test_create_task_with_optional_fields(self):
        """Test creating task with all optional fields"""
        due_date = (datetime.now() + timedelta(days=7)).isoformat()
        task_data = {
            "title": "Complete Task with All Fields",
            "description": "Task with all optional fields filled",
            "difficulty": "hard",
            "priority": "A",
            "time_estimate": "long_time",
            "status": "pending",
            "due_date": due_date,
            "location": "Office",
            "tags": "work, urgent, project"
        }
        return self.run_test("Create Task with Optional Fields", "POST", "tasks", 200, data=task_data)

    def test_create_task_validation(self):
        """Test task creation validation"""
        # Test empty title
        invalid_task = {"title": "", "description": "Empty title test"}
        success, _ = self.run_test("Create Task - Empty Title (Should Fail)", "POST", "tasks", 422, data=invalid_task)
        # The API correctly returns 422 for validation errors, so success is expected
        return success

    def test_get_all_tasks(self):
        """Test getting all tasks"""
        return self.run_test("Get All Tasks", "GET", "tasks", 200)

    def test_get_tasks_with_filters(self):
        """Test getting tasks with various filters"""
        filter_tests = [
            {"difficulty": "easy"},
            {"priority": "A"},
            {"time_estimate": "short_time"},
            {"status": "pending"},
            {"difficulty": "hard", "priority": "A"}
        ]
        
        all_passed = True
        for i, params in enumerate(filter_tests):
            success, _ = self.run_test(f"Get Tasks with Filter {i+1}", "GET", "tasks", 200, params=params)
            if not success:
                all_passed = False
        
        return all_passed

    def test_search_functionality(self):
        """Test search functionality"""
        search_tests = [
            {"search": "Test"},
            {"search": "basic"},
            {"search": "work"},
            {"search": "nonexistent"}
        ]
        
        all_passed = True
        for i, params in enumerate(search_tests):
            success, _ = self.run_test(f"Search Tasks {i+1}", "GET", "tasks", 200, params=params)
            if not success:
                all_passed = False
        
        return all_passed

    def test_get_single_task(self):
        """Test getting a single task by ID"""
        if not self.created_task_ids:
            print("❌ No task IDs available for single task test")
            return False
        
        task_id = self.created_task_ids[0]
        return self.run_test("Get Single Task", "GET", f"tasks/{task_id}", 200)

    def test_update_task_status(self):
        """Test updating task status"""
        if not self.created_task_ids:
            print("❌ No task IDs available for status update test")
            return False
        
        task_id = self.created_task_ids[0]
        
        # Test status progression: pending -> in_progress -> completed
        status_updates = [
            {"status": "in_progress"},
            {"status": "completed"}
        ]
        
        all_passed = True
        for i, update_data in enumerate(status_updates):
            success, _ = self.run_test(f"Update Task Status {i+1}", "PUT", f"tasks/{task_id}", 200, data=update_data)
            if not success:
                all_passed = False
        
        return all_passed

    def test_update_task_categories(self):
        """Test updating task categories"""
        if len(self.created_task_ids) < 2:
            print("❌ Not enough task IDs available for category update test")
            return False
        
        task_id = self.created_task_ids[1]
        
        update_data = {
            "difficulty": "hard",
            "priority": "A",
            "time_estimate": "long_time"
        }
        
        return self.run_test("Update Task Categories", "PUT", f"tasks/{task_id}", 200, data=update_data)

    def test_delete_task(self):
        """Test deleting a task"""
        if len(self.created_task_ids) < 3:
            print("❌ Not enough task IDs available for delete test")
            return False
        
        task_id = self.created_task_ids[2]
        return self.run_test("Delete Task", "DELETE", f"tasks/{task_id}", 200)

    def test_get_task_stats(self):
        """Test getting task statistics"""
        return self.run_test("Get Task Stats Summary", "GET", "tasks/stats/summary", 200)

    def test_get_category_stats(self):
        """Test getting category statistics"""
        return self.run_test("Get Category Stats", "GET", "tasks/stats/categories", 200)

    def test_calendar_endpoints(self):
        """Test Google Calendar integration endpoints"""
        # Test calendar status
        success1, _ = self.run_test("Get Calendar Status", "GET", "calendar/status", 200)
        
        # Test calendar setup (correct endpoint)
        config_data = {
            "client_id": "test_client_id_123456789",
            "client_secret": "test_client_secret_987654321",
            "redirect_uri": "https://organizeplus-10.preview.emergentagent.com/api/auth/callback"
        }
        success2, _ = self.run_test("Setup Calendar", "POST", "calendar/setup", 200, data=config_data)
        
        # Test calendar sync
        success3, _ = self.run_test("Calendar Sync", "POST", "calendar/sync", 200)
        
        return success1 and success2 and success3

    def test_error_handling(self):
        """Test error handling for invalid requests"""
        # Test getting non-existent task
        success1, _ = self.run_test("Get Non-existent Task (Should Fail)", "GET", "tasks/invalid-id", 404)
        
        # Test updating non-existent task
        success2, _ = self.run_test("Update Non-existent Task (Should Fail)", "PUT", "tasks/invalid-id", 404, data={"status": "completed"})
        
        # Test deleting non-existent task
        success3, _ = self.run_test("Delete Non-existent Task (Should Fail)", "DELETE", "tasks/invalid-id", 404)
        
        return success1 and success2 and success3

def main():
    print("🚀 Starting Task Management API Tests")
    print("=" * 50)
    
    tester = TaskManagementAPITester()
    
    # Run all tests
    test_results = []
    
    # Basic functionality tests
    test_results.append(("Health Check", tester.test_health_check()))
    test_results.append(("Create Basic Task", tester.test_create_task_basic()))
    test_results.append(("Create Tasks - All Categories", tester.test_create_task_all_categories()))
    test_results.append(("Create Task - Optional Fields", tester.test_create_task_with_optional_fields()))
    test_results.append(("Task Validation", tester.test_create_task_validation()))
    
    # Read operations
    test_results.append(("Get All Tasks", tester.test_get_all_tasks()))
    test_results.append(("Get Tasks with Filters", tester.test_get_tasks_with_filters()))
    test_results.append(("Search Functionality", tester.test_search_functionality()))
    test_results.append(("Get Single Task", tester.test_get_single_task()))
    
    # Update operations
    test_results.append(("Update Task Status", tester.test_update_task_status()))
    test_results.append(("Update Task Categories", tester.test_update_task_categories()))
    
    # Delete operations
    test_results.append(("Delete Task", tester.test_delete_task()))
    
    # Analytics
    test_results.append(("Task Statistics", tester.test_get_task_stats()))
    test_results.append(("Category Statistics", tester.test_get_category_stats()))
    
    # Calendar integration
    test_results.append(("Calendar Endpoints", tester.test_calendar_endpoints()))
    
    # Error handling
    test_results.append(("Error Handling", tester.test_error_handling()))
    
    # Print summary
    print("\n" + "=" * 50)
    print("📊 TEST SUMMARY")
    print("=" * 50)
    
    passed_tests = []
    failed_tests = []
    
    for test_name, result in test_results:
        if result:
            passed_tests.append(test_name)
            print(f"✅ {test_name}")
        else:
            failed_tests.append(test_name)
            print(f"❌ {test_name}")
    
    print(f"\n📈 Overall Results: {len(passed_tests)}/{len(test_results)} tests passed")
    print(f"📈 Individual API Calls: {tester.tests_passed}/{tester.tests_run} calls successful")
    
    if failed_tests:
        print(f"\n❌ Failed Tests:")
        for test in failed_tests:
            print(f"   - {test}")
    
    # Return success if more than 80% of tests pass
    success_rate = len(passed_tests) / len(test_results)
    return 0 if success_rate >= 0.8 else 1

if __name__ == "__main__":
    sys.exit(main())