import React, { useState, useEffect, useRef } from 'react';
import { Button } from './components/ui/button';
import { Input } from './components/ui/input';
import { Card, CardContent, CardHeader, CardTitle } from './components/ui/card';
import { Avatar, AvatarFallback } from './components/ui/avatar';
import { Badge } from './components/ui/badge';
import { ScrollArea } from './components/ui/scroll-area';
import { Separator } from './components/ui/separator';
import { 
  Bluetooth, 
  Send, 
  Users, 
  MessageCircle, 
  Circle,
  ArrowLeft,
  Smartphone
} from 'lucide-react';
import './App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:8001';

function App() {
  const [currentUser, setCurrentUser] = useState(null);
  const [users, setUsers] = useState([]);
  const [selectedContact, setSelectedContact] = useState(null);
  const [messages, setMessages] = useState([]);
  const [newMessage, setNewMessage] = useState('');
  const [isConnected, setIsConnected] = useState(false);
  const [screen, setScreen] = useState('setup'); // 'setup', 'contacts', 'chat'
  const [username, setUsername] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  
  const ws = useRef(null);
  const messagesEndRef = useRef(null);

  // Auto-scroll to bottom of messages
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Create user and connect
  const createUser = async () => {
    if (!username.trim()) return;
    
    setIsLoading(true);
    try {
      const response = await fetch(`${BACKEND_URL}/api/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ username: username.trim() }),
      });

      if (response.ok) {
        const data = await response.json();
        setCurrentUser(data.user);
        connectWebSocket(data.user.id);
        loadUsers(data.user.id);
        setScreen('contacts');
      } else {
        const error = await response.json();
        alert(error.detail || 'Error creating user');
      }
    } catch (error) {
      console.error('Error creating user:', error);
      alert('Error connecting to server');
    } finally {
      setIsLoading(false);
    }
  };

  // Connect to WebSocket
  const connectWebSocket = (userId) => {
    const wsUrl = BACKEND_URL.replace('https://', 'wss://').replace('http://', 'ws://');
    ws.current = new WebSocket(`${wsUrl}/api/ws/${userId}`);

    ws.current.onopen = () => {
      setIsConnected(true);
      console.log('Connected to WebSocket');
    };

    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'new_message') {
        // Only add message if it's for current chat
        if (selectedContact && 
           (data.message.sender_id === selectedContact.id || data.message.receiver_id === selectedContact.id)) {
          setMessages(prev => [...prev, data.message]);
        }
      } else if (data.type === 'user_status') {
        // Update user online status
        setUsers(prev => prev.map(user => 
          user.id === data.user_id 
            ? { ...user, is_online: data.is_online }
            : user
        ));
      }
    };

    ws.current.onclose = () => {
      setIsConnected(false);
      console.log('WebSocket disconnected');
    };

    ws.current.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
  };

  // Load all users
  const loadUsers = async (currentUserId) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/users?current_user_id=${currentUserId}`);
      if (response.ok) {
        const data = await response.json();
        setUsers(data.users);
      }
    } catch (error) {
      console.error('Error loading users:', error);
    }
  };

  // Load messages for selected contact
  const loadMessages = async (contactId) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/messages/${currentUser.id}/${contactId}`);
      if (response.ok) {
        const data = await response.json();
        setMessages(data.messages);
      }
    } catch (error) {
      console.error('Error loading messages:', error);
    }
  };

  // Send message
  const sendMessage = async () => {
    if (!newMessage.trim() || !selectedContact) return;

    try {
      const response = await fetch(`${BACKEND_URL}/api/messages`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          sender_id: currentUser.id,
          receiver_id: selectedContact.id,
          content: newMessage.trim(),
        }),
      });

      if (response.ok) {
        const data = await response.json();
        setMessages(prev => [...prev, data.message]);
        setNewMessage('');
      }
    } catch (error) {
      console.error('Error sending message:', error);
    }
  };

  // Select contact and load messages
  const selectContact = (contact) => {
    setSelectedContact(contact);
    loadMessages(contact.id);
    setScreen('chat');
  };

  // Setup Screen
  if (screen === 'setup') {
    return (
      <div className="app-container setup-screen">
        <div className="setup-content">
          <div className="bluetooth-icon">
            <Bluetooth size={80} className="text-blue-500" />
          </div>
          <h1 className="app-title">BlueChat</h1>
          <p className="app-subtitle">Connect and chat like Bluetooth</p>
          
          <Card className="setup-card">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Smartphone size={20} />
                Create Your Device ID
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <Input
                  placeholder="Enter your username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && createUser()}
                  className="text-center text-lg"
                />
                <Button 
                  onClick={createUser} 
                  disabled={!username.trim() || isLoading}
                  className="w-full h-12 text-lg"
                >
                  {isLoading ? 'Creating...' : 'Start Messaging'}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    );
  }

  // Contacts Screen
  if (screen === 'contacts') {
    return (
      <div className="app-container contacts-screen">
        <div className="header">
          <div className="header-content">
            <div className="user-info">
              <Avatar className="w-10 h-10">
                <AvatarFallback style={{backgroundColor: currentUser?.avatar_color}}>
                  {currentUser?.username?.charAt(0)?.toUpperCase()}
                </AvatarFallback>
              </Avatar>
              <div>
                <div className="font-semibold">{currentUser?.username}</div>
                <div className="text-xs text-gray-500">{currentUser?.device_id}</div>
              </div>
            </div>
            <Badge variant={isConnected ? "default" : "secondary"}>
              <Circle size={8} className={`mr-1 ${isConnected ? 'fill-green-500 text-green-500' : 'fill-gray-400 text-gray-400'}`} />
              {isConnected ? 'Online' : 'Offline'}
            </Badge>
          </div>
        </div>

        <div className="content">
          <div className="section-header">
            <Users size={18} />
            <span>Available Devices ({users.length})</span>
          </div>

          <ScrollArea className="contacts-list">
            {users.length === 0 ? (
              <div className="empty-state">
                <Bluetooth size={48} className="text-gray-400" />
                <p>No devices discovered</p>
                <p className="text-sm text-gray-500">Waiting for other users to come online...</p>
              </div>
            ) : (
              users.map((user) => (
                <div
                  key={user.id}
                  className="contact-item"
                  onClick={() => selectContact(user)}
                >
                  <Avatar className="w-12 h-12">
                    <AvatarFallback style={{backgroundColor: user.avatar_color}}>
                      {user.username.charAt(0).toUpperCase()}
                    </AvatarFallback>
                  </Avatar>
                  <div className="contact-info">
                    <div className="contact-name">{user.username}</div>
                    <div className="contact-id">{user.device_id}</div>
                  </div>
                  <Badge variant={user.is_online ? "default" : "secondary"} className="contact-status">
                    <Circle size={8} className={`mr-1 ${user.is_online ? 'fill-green-500 text-green-500' : 'fill-gray-400 text-gray-400'}`} />
                    {user.is_online ? 'Online' : 'Offline'}
                  </Badge>
                </div>
              ))
            )}
          </ScrollArea>
        </div>
      </div>
    );
  }

  // Chat Screen
  if (screen === 'chat' && selectedContact) {
    return (
      <div className="app-container chat-screen">
        <div className="chat-header">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setScreen('contacts')}
            className="p-2"
          >
            <ArrowLeft size={20} />
          </Button>
          <div className="chat-contact-info">
            <Avatar className="w-8 h-8">
              <AvatarFallback style={{backgroundColor: selectedContact.avatar_color}}>
                {selectedContact.username.charAt(0).toUpperCase()}
              </AvatarFallback>
            </Avatar>
            <div>
              <div className="font-semibold">{selectedContact.username}</div>
              <div className="text-xs text-gray-500">
                {selectedContact.is_online ? 'Online' : 'Offline'}
              </div>
            </div>
          </div>
          <Badge variant={selectedContact.is_online ? "default" : "secondary"}>
            <Circle size={6} className={`mr-1 ${selectedContact.is_online ? 'fill-green-500 text-green-500' : 'fill-gray-400 text-gray-400'}`} />
          </Badge>
        </div>

        <ScrollArea className="messages-container">
          {messages.length === 0 ? (
            <div className="empty-chat">
              <MessageCircle size={48} className="text-gray-400" />
              <p>No messages yet</p>
              <p className="text-sm text-gray-500">Start the conversation!</p>
            </div>
          ) : (
            messages.map((message) => (
              <div
                key={message.id}
                className={`message ${message.sender_id === currentUser.id ? 'sent' : 'received'}`}
              >
                <div className="message-content">
                  {message.content}
                </div>
                <div className="message-time">
                  {new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </div>
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </ScrollArea>

        <div className="message-input">
          <Input
            placeholder="Type a message..."
            value={newMessage}
            onChange={(e) => setNewMessage(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
            className="flex-1"
          />
          <Button
            onClick={sendMessage}
            disabled={!newMessage.trim()}
            size="sm"
            className="ml-2 px-4"
          >
            <Send size={16} />
          </Button>
        </div>
      </div>
    );
  }

  return null;
}

export default App;