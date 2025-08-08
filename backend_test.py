import requests
import sys
import json
import time
from datetime import datetime

class BlueChat_API_Tester:
    def __init__(self, base_url="https://8a62b4c5-e2df-44b3-8502-cd4794ea7a04.preview.emergentagent.com"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.created_users = []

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

            print(f"   Status Code: {response.status_code}")
            
            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Expected {expected_status}, got {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_health_check(self):
        """Test health endpoint"""
        success, response = self.run_test(
            "Health Check",
            "GET",
            "api/health",
            200
        )
        return success

    def test_create_user(self, username):
        """Test user creation"""
        success, response = self.run_test(
            f"Create User '{username}'",
            "POST",
            "api/users",
            200,
            data={"username": username}
        )
        if success and 'user' in response:
            user = response['user']
            self.created_users.append(user)
            print(f"   Created user: {user['username']} with ID: {user['id']}")
            print(f"   Device ID: {user['device_id']}")
            return user
        return None

    def test_duplicate_user(self, username):
        """Test duplicate username handling"""
        success, response = self.run_test(
            f"Duplicate User '{username}' (should fail)",
            "POST",
            "api/users",
            400,
            data={"username": username}
        )
        return success

    def test_get_user(self, user_id):
        """Test getting a specific user"""
        success, response = self.run_test(
            f"Get User by ID",
            "GET",
            f"api/users/{user_id}",
            200
        )
        return success, response

    def test_get_all_users(self, current_user_id=None):
        """Test getting all users"""
        params = {"current_user_id": current_user_id} if current_user_id else None
        success, response = self.run_test(
            "Get All Users",
            "GET",
            "api/users",
            200,
            params=params
        )
        if success and 'users' in response:
            print(f"   Found {len(response['users'])} users")
        return success, response

    def test_send_message(self, sender_id, receiver_id, content):
        """Test sending a message"""
        success, response = self.run_test(
            f"Send Message",
            "POST",
            "api/messages",
            200,
            data={
                "sender_id": sender_id,
                "receiver_id": receiver_id,
                "content": content
            }
        )
        if success and 'message' in response:
            message = response['message']
            print(f"   Message ID: {message['id']}")
            print(f"   Delivered: {response.get('delivered', False)}")
            return message
        return None

    def test_get_messages(self, user_id, contact_id):
        """Test getting messages between two users"""
        success, response = self.run_test(
            f"Get Messages",
            "GET",
            f"api/messages/{user_id}/{contact_id}",
            200
        )
        if success and 'messages' in response:
            print(f"   Found {len(response['messages'])} messages")
        return success, response

def main():
    print("🚀 Starting BlueChat API Tests")
    print("=" * 50)
    
    # Setup
    tester = BlueChat_API_Tester()
    timestamp = datetime.now().strftime('%H%M%S')
    
    # Test 1: Health Check
    if not tester.test_health_check():
        print("❌ Health check failed, stopping tests")
        return 1

    # Test 2: Create Users
    user1 = tester.test_create_user(f"alice_{timestamp}")
    if not user1:
        print("❌ User creation failed, stopping tests")
        return 1

    user2 = tester.test_create_user(f"bob_{timestamp}")
    if not user2:
        print("❌ Second user creation failed, stopping tests")
        return 1

    # Test 3: Duplicate Username
    if not tester.test_duplicate_user(f"alice_{timestamp}"):
        print("❌ Duplicate username test failed")

    # Test 4: Get User by ID
    success, user_data = tester.test_get_user(user1['id'])
    if not success:
        print("❌ Get user by ID failed")

    # Test 5: Get All Users
    success, all_users = tester.test_get_all_users()
    if not success:
        print("❌ Get all users failed")

    # Test 6: Get Users excluding current user
    success, filtered_users = tester.test_get_all_users(user1['id'])
    if not success:
        print("❌ Get filtered users failed")

    # Test 7: Send Message
    message = tester.test_send_message(
        user1['id'], 
        user2['id'], 
        "Hello from Alice! This is a test message."
    )
    if not message:
        print("❌ Send message failed")

    # Test 8: Send Reply
    reply_message = tester.test_send_message(
        user2['id'], 
        user1['id'], 
        "Hi Alice! Got your message. This is Bob replying."
    )
    if not reply_message:
        print("❌ Send reply failed")

    # Test 9: Get Messages
    success, messages = tester.test_get_messages(user1['id'], user2['id'])
    if not success:
        print("❌ Get messages failed")

    # Test 10: Get Messages (reverse order)
    success, messages_reverse = tester.test_get_messages(user2['id'], user1['id'])
    if not success:
        print("❌ Get messages (reverse) failed")

    # Print final results
    print("\n" + "=" * 50)
    print(f"📊 API Tests Summary:")
    print(f"   Tests Run: {tester.tests_run}")
    print(f"   Tests Passed: {tester.tests_passed}")
    print(f"   Success Rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if tester.created_users:
        print(f"\n👥 Created Users:")
        for user in tester.created_users:
            print(f"   - {user['username']} (ID: {user['id']}, Device: {user['device_id']})")

    return 0 if tester.tests_passed == tester.tests_run else 1

if __name__ == "__main__":
    sys.exit(main())